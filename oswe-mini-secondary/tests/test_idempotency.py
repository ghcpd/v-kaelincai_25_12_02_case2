import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mocks.calendar_mock import CalendarSuccessMock
from src.appointments import AppointmentService


def load_sample(idx=0):
    p = os.path.join(os.path.dirname(__file__), '..', 'data', 'test_data.json')
    with open(p) as f:
        data = json.load(f)
    return data[idx]


def test_idempotency_prevents_duplicate_creates():
    cal = CalendarSuccessMock()
    svc = AppointmentService(cal)
    payload = load_sample(1)

    r1 = svc.create_appointment(payload)
    r2 = svc.create_appointment(payload)

    # both return the same appointment_id and only one remote event exists
    assert r1['appointment_id'] == r2['appointment_id']
    assert len(cal.events) == 1
