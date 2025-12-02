import asyncio
from datetime import datetime
import json
import pytest

from src.appointment_service import AppointmentService
from src.models import AppointmentCreateRequest
from src.circuit_breaker import CircuitOpen
from mocks.api_v2 import AvailabilityMock, CalendarMock, NotificationMock


@pytest.mark.asyncio
async def test_healthy_path(test_data):
    scenario = next(x for x in test_data["appointments"] if x["id"] == "healthy_path")
    req = AppointmentCreateRequest.from_dict(scenario["request"])
    service = AppointmentService(
        availability_client=AvailabilityMock(),
        calendar_client=CalendarMock(),
        notification_client=NotificationMock(),
    )
    resp = await service.create_appointment(req, request_id="req-healthy")
    assert resp["state"] == scenario["expected_state"]
    assert resp["idempotent"] is False
    events = await service.outbox.get_events()
    assert any(e.event_type == "AppointmentConfirmed" for e in events)


@pytest.mark.asyncio
async def test_idempotency(test_data):
    scenario = next(x for x in test_data["appointments"] if x["id"] == "idempotency")
    req = AppointmentCreateRequest.from_dict(scenario["request"])
    service = AppointmentService(
        availability_client=AvailabilityMock(),
        calendar_client=CalendarMock(),
        notification_client=NotificationMock(),
    )
    first = await service.create_appointment(req, request_id="req-idem-1")
    second = await service.create_appointment(req, request_id="req-idem-2")
    assert first["appointment_id"] == second["appointment_id"]
    assert second["idempotent"] is True
    assert service.metrics["idempotency_hits"] == 1


@pytest.mark.asyncio
async def test_retry_backoff(test_data):
    scenario = next(x for x in test_data["appointments"] if x["id"] == "retry_backoff")
    req = AppointmentCreateRequest.from_dict(scenario["request"])
    availability = AvailabilityMock(failures_before_success=1)
    service = AppointmentService(
        availability_client=availability,
        calendar_client=CalendarMock(),
        notification_client=NotificationMock(),
        config={"availability_retries": 2, "availability_timeout": 0.2},
    )
    resp = await service.create_appointment(req, request_id="req-retry")
    assert resp["state"] == scenario["expected_state"]
    assert availability.calls == 2  # one failure, one success


@pytest.mark.asyncio
async def test_circuit_breaker_fast_fail(test_data):
    scenario = next(x for x in test_data["appointments"] if x["id"] == "circuit_breaker_timeout")
    req = AppointmentCreateRequest.from_dict(scenario["request"])
    # Force immediate failures to trip the breaker
    calendar = CalendarMock(failures_before_success=10, delay_seconds=0.0)
    service = AppointmentService(
        availability_client=AvailabilityMock(),
        calendar_client=calendar,
        notification_client=NotificationMock(),
        config={
            "calendar_retries": 0,
            "calendar_timeout": 0.1,
            "calendar_failure_threshold": 1,
            "calendar_reset_timeout": 0.5,
        },
    )
    # First call should fail gracefully (calendar failure => FAILED state)
    resp1 = await service.create_appointment(req, request_id="req-cb-1")
    assert resp1["state"] == "FAILED" or resp1.get("error_code") == "CALENDAR_FAILURE"
    # Circuit should be open after first failure
    assert service.breakers["calendar"].state == "open"


@pytest.mark.asyncio
async def test_saga_compensation_outbox(test_data):
    scenario = next(x for x in test_data["appointments"] if x["id"] == "saga_compensation")
    req = AppointmentCreateRequest.from_dict(scenario["request"])
    availability = AvailabilityMock()
    calendar = CalendarMock(failures_before_success=3)
    service = AppointmentService(
        availability_client=availability,
        calendar_client=calendar,
        notification_client=NotificationMock(),
        config={"calendar_retries": 1, "calendar_timeout": 0.1},
    )
    resp = await service.create_appointment(req, request_id="req-saga")
    assert resp["state"] == scenario["expected_state"]
    # Compensation should have released slot
    assert len(availability.released) >= 1
    events = await service.outbox.get_events()
    assert any(e.event_type == "AppointmentFailed" for e in events)
