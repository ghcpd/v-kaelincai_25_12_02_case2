import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from mocks.calendar_mock import CalendarSuccessMock
from src.appointments import AppointmentService


def load_sample(idx=4):
    p = os.path.join(os.path.dirname(__file__), '..', 'data', 'test_data.json')
    with open(p) as f:
        data = json.load(f)
    return data[idx]


def test_reconcile_detects_missing_remote_and_compensates():
    cal = CalendarSuccessMock()
    svc = AppointmentService(cal)
    payload = load_sample()

    rec = svc.create_appointment(payload)

    # simulate remote event being deleted (remote state lost)
    aid = rec['appointment_id']
    # simulate remote store empty (event deleted)
    remote_map = {}

    report = svc.reconcile(remote_map)
    # the appointment had a remote_event originally; since remote is gone, it's missing_remote
    assert aid in report['missing_remote']

    # compensation: try to cancel if remote exists (no-op here)
    svc.cancel_appointment(aid)

    # now simulate an "orphaned remote" (event exists but local DB has no matching appointment)
    cal.events['evt-orphan'] = {'event_id': 'evt-orphan', 'appointment_id': 'missing-123'}
    remote_map = {eid: ev for eid, ev in cal.events.items()}
    report2 = svc.reconcile(remote_map)
    assert 'evt-orphan' in report2['extra_remote']
