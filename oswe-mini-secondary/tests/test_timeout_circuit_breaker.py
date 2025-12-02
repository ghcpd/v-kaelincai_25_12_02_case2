import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from mocks.calendar_mock import CalendarTimeoutMock
from src.appointments import AppointmentService, CircuitOpen


def load_sample(idx=3):
    p = os.path.join(os.path.dirname(__file__), '..', 'data', 'test_data.json')
    with open(p) as f:
        data = json.load(f)
    return data[idx]


def test_timeout_triggers_circuit_breaker_opening():
    cal = CalendarTimeoutMock()
    # low thresholds to trigger quickly
    svc = AppointmentService(cal, max_retries=1, cb_fail_threshold=2, cb_reset_seconds=1)

    payload = load_sample()

    # first call(s) will timeout and retry, eventually increments failures
    try:
        svc.create_appointment(payload)
    except Exception:
        pass

    # perform second call to trigger circuit open
    try:
        svc.create_appointment({'idempotency_key': 'tmp-key', 'when': 'x', 'user': {'id': 'u'}})
    except CircuitOpen:
        opened = True
    else:
        opened = False

    assert opened, "Circuit should be open after repeated timeouts"
