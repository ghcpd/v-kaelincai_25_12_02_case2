import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from mocks.calendar_mock import CalendarTransientFailureMock
from src.appointments import AppointmentService


def load_sample(idx=2):
    p = os.path.join(os.path.dirname(__file__), '..', 'data', 'test_data.json')
    with open(p) as f:
        data = json.load(f)
    return data[idx]


def test_retry_succeeds_after_transient_errors():
    # calendar will fail twice then succeed
    cal = CalendarTransientFailureMock(fail_times=2)
    svc = AppointmentService(cal, max_retries=3)
    payload = load_sample()

    rec = svc.create_appointment(payload)

    assert rec['status'] == 'confirmed'
    # expect 3 calls (2 failures + 1 success)
    assert cal.calls == 3
