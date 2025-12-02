import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.appointments import AppointmentService
from mocks.calendar_mock import CalendarSuccessMock


def load_sample():
    p = os.path.join(os.path.dirname(__file__), '..', 'data', 'test_data.json')
    with open(p) as f:
        data = json.load(f)
    return data[0]


def test_healthy_create_confirms_and_cleans_outbox():
    cal = CalendarSuccessMock()
    svc = AppointmentService(cal)
    payload = load_sample()

    rec = svc.create_appointment(payload)

    assert rec['status'] == 'confirmed'
    assert rec['remote_event'] is not None
    # outbox must be drained
    assert svc.outbox.peek() == []
    assert list(cal.events.values())[0]['appointment_id'] == rec['appointment_id']
