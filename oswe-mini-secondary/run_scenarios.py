import json
import time
import os

from src.appointments import AppointmentService, CircuitOpen
from mocks.calendar_mock import (
    CalendarSuccessMock,
    CalendarTransientFailureMock,
    CalendarTimeoutMock,
)

ROOT = os.path.dirname(__file__)
DATA_PATH = os.path.join(ROOT, 'data', 'test_data.json')
RESULTS_PATH = os.path.join(ROOT, 'results')

def load_data():
    with open(DATA_PATH) as f:
        return json.load(f)


def run_healthy(data):
    cal = CalendarSuccessMock()
    svc = AppointmentService(cal)
    start = time.time()
    rec = svc.create_appointment(data[0])
    elapsed = (time.time() - start) * 1000
    return {
        'scenario': 'healthy',
        'success': rec['status'] == 'confirmed',
        'appointment_id': rec['appointment_id'],
        'time_ms': elapsed,
        'outbox_remaining': len(svc.outbox.peek()),
        'remote_count': len(cal.events),
    }


def run_idempotency(data):
    cal = CalendarSuccessMock()
    svc = AppointmentService(cal)
    r1 = svc.create_appointment(data[1])
    r2 = svc.create_appointment(data[1])
    return {
        'scenario': 'idempotency',
        'same_id': r1['appointment_id'] == r2['appointment_id'],
        'remote_count': len(cal.events),
    }


def run_retry(data):
    cal = CalendarTransientFailureMock(fail_times=2)
    svc = AppointmentService(cal, max_retries=3)
    rec = svc.create_appointment(data[2])
    return {
        'scenario': 'retry',
        'success': rec['status'] == 'confirmed',
        'attempts': cal.calls,
    }


def run_circuit_breaker(data):
    cal = CalendarTimeoutMock()
    svc = AppointmentService(cal, max_retries=1, cb_fail_threshold=2, cb_reset_seconds=1)
    result = {'scenario': 'circuit_breaker', 'opened': False}
    try:
        svc.create_appointment(data[3])
    except Exception:
        pass

    try:
        svc.create_appointment({'idempotency_key': 'tmp', 'when': 'now', 'user': {'id': 'u1'}})
    except CircuitOpen:
        result['opened'] = True

    return result


def run_reconcile_and_compensate(data):
    cal = CalendarSuccessMock()
    svc = AppointmentService(cal)
    rec = svc.create_appointment(data[4])
    aid = rec['appointment_id']
    # remove remote map to simulate remote deleted
    remote_map = {}
    rep = svc.reconcile(remote_map)
    # simulate orphan remote
    cal.events['evt-orphan'] = {'event_id': 'evt-orphan', 'appointment_id': 'missing-123'}
    rep2 = svc.reconcile({eid: ev for eid, ev in cal.events.items()})

    return {
        'scenario': 'reconcile',
        'missing_remote': rep['missing_remote'],
        'extra_remote': rep2['extra_remote'],
    }


def main():
    data = load_data()
    os.makedirs(RESULTS_PATH, exist_ok=True)
    results = []

    results.append(run_healthy(data))
    results.append(run_idempotency(data))
    results.append(run_retry(data))
    results.append(run_circuit_breaker(data))
    results.append(run_reconcile_and_compensate(data))

    out = {'results': results}
    with open(os.path.join(RESULTS_PATH, 'results_post.json'), 'w') as f:
        json.dump(out, f, indent=2)

    print('Wrote results_post.json')


if __name__ == '__main__':
    main()
