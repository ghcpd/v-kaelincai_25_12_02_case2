import uuid
import time
from typing import Tuple

from .domain import AppointmentRequest, Appointment, AppointmentStateMachine, AppointmentState
from .idempotency import IdempotencyStore
from .outbox import Outbox
from .logger import log


class CircuitBreaker:
    def __init__(self, failure_threshold=3, reset_timeout_sec=5):
        self.failure_threshold = failure_threshold
        self.reset_timeout_sec = reset_timeout_sec
        self.failures = 0
        self.opened_at = None

    def allow(self) -> bool:
        if self.opened_at is None:
            return True
        if time.time() - self.opened_at >= self.reset_timeout_sec:
            self.opened_at = None
            self.failures = 0
            return True
        return False

    def record_success(self):
        self.failures = 0
        self.opened_at = None

    def record_failure(self):
        self.failures += 1
        if self.failures >= self.failure_threshold:
            self.opened_at = time.time()


class AppointmentService:
    def __init__(self, availability, notification, payment, outbox: Outbox, idempotency_store: IdempotencyStore, circuit_breaker: CircuitBreaker, metrics=None):
        self.availability = availability
        self.notification = notification
        self.payment = payment
        self.outbox = outbox
        self.idempotency_store = idempotency_store
        self.circuit_breaker = circuit_breaker
        self.metrics = metrics

    def book(self, req: AppointmentRequest) -> Tuple[Appointment, bool]:
        # Idempotency check
        def create_new():
            appointment_id = str(uuid.uuid4())
            return Appointment(
                appointment_id=appointment_id,
                request_id=req.request_id,
                state=AppointmentState.INIT,
                slot_id=req.slot_id,
                customer_id=req.customer_id,
                provider_id=req.provider_id,
            )
        appointment, was_cached = self.idempotency_store.get_or_set(req.idempotency_key, create_new)
        sm = AppointmentStateMachine(appointment)

        log("INFO", "request_received", req.request_id, appointment.appointment_id, req.idempotency_key, f"cached={was_cached}")
        if was_cached:
            if self.metrics:
                self.metrics.record_idempotent_hit()
            return appointment, True

        # Validate
        sm.apply("validate_ok")

        # Circuit breaker guard for availability
        if not self.circuit_breaker.allow():
            sm.apply("timeout", {"component": "availability", "reason": "circuit_open"})
            log("WARN", "circuit_open", req.request_id, appointment.appointment_id, req.idempotency_key)
            if self.metrics:
                self.metrics.record_failure()
            return appointment, False

        reserved = self._reserve_with_retry(req)
        if not reserved:
            self.circuit_breaker.record_failure()
            sm.apply("reserve_failed", {"component": "availability"})
            self._emit_outbox("reservation_failed", req, appointment)
            if self.metrics:
                self.metrics.record_failure()
            return appointment, False
        self.circuit_breaker.record_success()
        sm.apply("reserve_ok", {"slot_id": req.slot_id})

        # Confirm (persist)
        sm.apply("confirm_ok")
        self._emit_outbox("appointment_confirmed", req, appointment)

        # Notify with retry/backoff
        if not self._notify_with_retry(req, appointment):
            sm.apply("notify_failed", {"component": "notification"})
            # Compensation: release slot
            self.availability.release(req.slot_id)
            sm.apply("compensated", {"component": "availability"})
            self._emit_outbox("notification_failed", req, appointment)
            if self.metrics:
                self.metrics.record_failure()
            return appointment, False

        sm.apply("notify_ok")
        self._emit_outbox("notification_sent", req, appointment)
        if self.metrics:
            self.metrics.record_success()
        return appointment, True

    def _reserve_with_retry(self, req: AppointmentRequest, attempts=2, backoff_ms=50):
        for i in range(attempts):
            ok = self.availability.reserve(req.slot_id, req.provider_id)
            if ok:
                return True
            if self.metrics:
                self.metrics.record_retry()
            time.sleep(backoff_ms / 1000.0 * (2 ** i))
        return False

    def _notify_with_retry(self, req: AppointmentRequest, appointment: Appointment, attempts=3, backoff_ms=100):
        for i in range(attempts):
            ok = self.notification.send(appointment.appointment_id, req.customer_id)
            if ok:
                return True
            if self.metrics:
                self.metrics.record_retry()
            time.sleep(backoff_ms / 1000.0 * (2 ** i))
        return False

    def _emit_outbox(self, event_type: str, req: AppointmentRequest, appointment: Appointment):
        self.outbox.add({
            "type": event_type,
            "request_id": req.request_id,
            "appointment_id": appointment.appointment_id,
            "state": appointment.state,
        })
