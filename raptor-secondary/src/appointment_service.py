import asyncio
from datetime import datetime
from typing import Dict, Optional
from uuid import uuid4

from .models import AppointmentCreateRequest, Appointment, AppointmentState
from .idempotency import InMemoryIdempotencyStore
from .circuit_breaker import CircuitBreaker, CircuitOpen
from .retry import retry_async
from .outbox import InMemoryOutbox
from .logger import get_logger

logger = get_logger(__name__)


class AppointmentService:
    def __init__(
        self,
        idempotency_store: Optional[InMemoryIdempotencyStore] = None,
        outbox: Optional[InMemoryOutbox] = None,
        availability_client=None,
        calendar_client=None,
        notification_client=None,
        config: Optional[Dict] = None,
    ):
        self.idempotency_store = idempotency_store or InMemoryIdempotencyStore()
        self.outbox = outbox or InMemoryOutbox()
        if availability_client is None or calendar_client is None or notification_client is None:
            raise ValueError("All clients (availability, calendar, notification) must be provided")
        self.availability_client = availability_client
        self.calendar_client = calendar_client
        self.notification_client = notification_client
        self.config = config or {}
        self._appointments: Dict[str, Appointment] = {}
        self._lock = asyncio.Lock()
        self.breakers = {
            "availability": CircuitBreaker(
                failure_threshold=self.config.get("availability_failure_threshold", 3),
                reset_timeout=self.config.get("availability_reset_timeout", 2.0),
            ),
            "calendar": CircuitBreaker(
                failure_threshold=self.config.get("calendar_failure_threshold", 3),
                reset_timeout=self.config.get("calendar_reset_timeout", 2.0),
            ),
            "notification": CircuitBreaker(
                failure_threshold=self.config.get("notification_failure_threshold", 3),
                reset_timeout=self.config.get("notification_reset_timeout", 2.0),
            ),
        }
        self.metrics = {
            "idempotency_hits": 0,
            "retries": 0,
            "circuit_open": 0,
            "saga_compensation": 0,
        }

    def _idempotency_key(self, req: AppointmentCreateRequest) -> str:
        return f"{req.tenant_id}:{req.client_token}"

    async def _call_with_breaker(self, name: str, func, *args, **kwargs):
        try:
            return await self.breakers[name].call(func, *args, **kwargs)
        except CircuitOpen:
            self.metrics["circuit_open"] += 1
            raise

    async def create_appointment(
        self, req: AppointmentCreateRequest, request_id: str, deadline_ms: Optional[int] = None
    ) -> Dict:
        key = self._idempotency_key(req)
        existing = await self.idempotency_store.get(key)
        if existing:
            self.metrics["idempotency_hits"] += 1
            resp = existing.response.copy()
            resp["idempotent"] = True
            return resp

        # Reserve slot with retries + circuit breaker
        async def reserve():
            return await self._call_with_breaker(
                "availability", self.availability_client.reserve_slot, req.tenant_id, req.provider_id, req.slot
            )

        try:
            reservation_id = await retry_async(
                reserve,
                retries=self.config.get("availability_retries", 2),
                backoff_base=self.config.get("availability_backoff_base", 0.1),
                backoff_factor=self.config.get("availability_backoff_factor", 2.0),
                timeout=self.config.get("availability_timeout", 1.0),
            )
        except Exception as ex:
            logger.info("reserve_failed", err=str(ex))
            raise

        now = datetime.utcnow()
        appointment_id = str(uuid4())
        appt = Appointment(
            appointment_id=appointment_id,
            tenant_id=req.tenant_id,
            state=AppointmentState.RESERVED,
            customer_id=req.customer.id,
            provider_id=req.provider_id,
            slot_start=req.slot.start_at,
            slot_end=req.slot.end_at,
            timezone=req.slot.timezone,
            idempotency_key=key,
            version=0,
            created_at=now,
            updated_at=now,
        )
        # Optionally store reservation_id in metadata (not part of model; kept in a side map)
        appt_reservation_id = reservation_id
        appt_calendar_event_id = None

        # Forward to calendar
        async def create_event():
            return await self._call_with_breaker(
                "calendar", self.calendar_client.create_event, req.tenant_id, req.provider_id, req.slot, req.to_dict()
            )

        try:
            appt_calendar_event_id = await retry_async(
                create_event,
                retries=self.config.get("calendar_retries", 2),
                backoff_base=self.config.get("calendar_backoff_base", 0.1),
                backoff_factor=self.config.get("calendar_backoff_factor", 2.0),
                timeout=self.config.get("calendar_timeout", 1.0),
            )
        except Exception as ex:
            if isinstance(ex, CircuitOpen):
                raise
            # Compensation: release reservation
            self.metrics["saga_compensation"] += 1
            try:
                await self.availability_client.release_slot(appt_reservation_id)
            except Exception:
                pass
            appt.state = AppointmentState.FAILED
            appt.error_code = "CALENDAR_FAILURE"
            appt.updated_at = datetime.utcnow()
            async with self._lock:
                self._appointments[appointment_id] = appt
            await self.outbox.add_event(
                aggregate_type="appointment",
                aggregate_id=appointment_id,
                event_type="AppointmentFailed",
                payload={"error_code": appt.error_code},
                headers={"request_id": request_id},
            )
            resp = {
                "appointment_id": appointment_id,
                "state": appt.state,
                "error_code": appt.error_code,
            }
            await self.idempotency_store.put_if_absent(key, resp)
            return resp

        # Update state to confirmed
        appt.state = AppointmentState.CONFIRMED
        appt.version += 1
        appt.updated_at = datetime.utcnow()

        async with self._lock:
            self._appointments[appointment_id] = appt

        # Notification: best-effort; failure doesn't change primary state
        async def notify():
            return await self._call_with_breaker(
                "notification",
                self.notification_client.send_confirmation,
                appointment_id,
                {"customer_id": req.customer.id},
            )

        try:
            await retry_async(
                notify,
                retries=self.config.get("notification_retries", 2),
                backoff_base=self.config.get("notification_backoff_base", 0.1),
                backoff_factor=self.config.get("notification_backoff_factor", 2.0),
                timeout=self.config.get("notification_timeout", 1.0),
            )
            notification_sent = True
        except Exception as ex:
            notification_sent = False
            logger.info("notification_failed", err=str(ex))

        await self.outbox.add_event(
            aggregate_type="appointment",
            aggregate_id=appointment_id,
            event_type="AppointmentConfirmed",
            payload={"calendar_event_id": appt_calendar_event_id},
            headers={"request_id": request_id},
        )

        resp = {
            "appointment_id": appointment_id,
            "state": appt.state,
            "notification_sent": notification_sent,
            "idempotent": False,
        }
        await self.idempotency_store.put_if_absent(key, resp)
        return resp

    async def cancel_appointment(self, appointment_id: str, request_id: str, reason_code: str) -> Dict:
        async with self._lock:
            appt = self._appointments.get(appointment_id)
        if not appt:
            raise KeyError("appointment_not_found")

        # For brevity, we don't track calendar_event_id in model; assume cancellation always succeeds here.
        appt.state = AppointmentState.CANCELLED
        appt.reason_code = reason_code
        appt.version += 1
        appt.updated_at = datetime.utcnow()

        async with self._lock:
            self._appointments[appointment_id] = appt

        await self.outbox.add_event(
            aggregate_type="appointment",
            aggregate_id=appointment_id,
            event_type="AppointmentCancelled",
            payload={"reason_code": reason_code},
            headers={"request_id": request_id},
        )
        return {"appointment_id": appointment_id, "state": appt.state}

    async def get_appointment(self, appointment_id: str) -> Optional[Appointment]:
        async with self._lock:
            return self._appointments.get(appointment_id)
