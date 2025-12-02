import json
from pathlib import Path

from src.domain import AppointmentRequest
from src.idempotency import IdempotencyStore
from src.outbox import Outbox
from src.metrics import MetricsRecorder
from src.services import AppointmentService, CircuitBreaker
from src.logger import configure_log_file
from mocks.availability import AvailabilityServiceMock
from mocks.notification import NotificationServiceMock
from mocks.payment import PaymentServiceMock

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "test_data.json"
LOG_PATH = ROOT / "logs" / "log_post.txt"
RESULTS_PATH = ROOT / "results" / "results_post.json"

configure_log_file(str(LOG_PATH))


def load_cases():
    return json.loads(DATA.read_text())


def make_service(case, metrics: MetricsRecorder):
    availability = AvailabilityServiceMock(case["slots"], fail_once=case.get("availability_fail_once", False), delay_ms=case.get("availability_delay_ms", 0))
    notification = NotificationServiceMock(fail_times=case.get("notification_fail_times", 0), delay_ms=case.get("notification_delay_ms", 0))
    payment = PaymentServiceMock(should_fail=case.get("payment_fail", False))
    outbox = Outbox()
    idem_store = IdempotencyStore()
    cb = CircuitBreaker(failure_threshold=case.get("cb_failure_threshold", 3), reset_timeout_sec=case.get("cb_reset_timeout_sec", 1))
    service = AppointmentService(availability, notification, payment, outbox, idem_store, cb, metrics=metrics)
    return service, outbox, idem_store


def test_cases():
    cases = load_cases()
    metrics = MetricsRecorder()
    for case in cases:
        req = AppointmentRequest(**case["request"])
        service, outbox, idem_store = make_service(case, metrics)
        appt, ok = service.book(req)
        if case.get("idempotent_repeat"):
            appt2, cached = service.book(req)
            assert cached is True
            assert appt2.appointment_id == appt.appointment_id
        # assert expectations
        expected_state = case["expected_state"]
        assert appt.state.value == expected_state or appt.state.name == expected_state
        # Outbox should contain expected events
        events = outbox.drain()
        expected_events = case.get("expected_events")
        if expected_events:
            assert [e['type'] for e in events] == expected_events
    metrics.dump(str(RESULTS_PATH))
