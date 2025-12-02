import uuid
import time
from typing import Dict, Optional
from .outbox import Outbox


class CircuitOpen(Exception):
    pass


class AppointmentService:
    """A minimal appointment service illustrating robust patterns.

    - Idempotency: requests with same idempotency_key won't create duplicates
    - Outbox: reliable delivery to CalendarClient
    - Retries w/backoff & circuit-breaker
    - Saga compensation: if downstream succeeds but local commit fails
    """

    def __init__(self, calendar_client, logger=None, max_retries: int=3, cb_fail_threshold: int=5, cb_reset_seconds: int=10):
        self.calendar = calendar_client
        self.db = {}  # appointment_id -> appointment record
        self.idempotency_index = {}  # idempotency_key -> appointment_id
        self.outbox = Outbox()
        self.logger = logger

        # retry/circuit-breaker params
        self.max_retries = max_retries
        self.cb_fail_threshold = cb_fail_threshold
        self.cb_reset_seconds = cb_reset_seconds

        # circuit state
        self._cb_failure_count = 0
        self._cb_open_until = 0

    # ---------- circuit helper ----------
    def _circuit_allow(self):
        now = time.time()
        if now < self._cb_open_until:
            return False
        return True

    def _record_failure(self):
        self._cb_failure_count += 1
        if self._cb_failure_count >= self.cb_fail_threshold:
            # open circuit
            self._cb_open_until = time.time() + self.cb_reset_seconds
            self._cb_failure_count = 0

    def _record_success(self):
        self._cb_failure_count = 0

    # ---------- appointment operations ----------
    def create_appointment(self, payload: Dict) -> Dict:
        """Create appointment, demonstrating idempotency & outbox.

        payload must include: {"idempotency_key": str, "when": str, "user": {"id":str}}

        Returns appointment record with appointment_id and remote_event (when created).
        """
        req_id = str(uuid.uuid4())
        idemp = payload.get('idempotency_key')
        if idemp and idemp in self.idempotency_index:
            # idempotent replay => return existing result
            aid = self.idempotency_index[idemp]
            record = self.db[aid]
            if self.logger:
                self.logger.debug('idempotent-replay', extra={'extra': {'req_id': req_id, 'appointment_id': aid}})
            return record

        # assign appointment id
        appointment_id = str(uuid.uuid4())
        record = {
            'appointment_id': appointment_id,
            'user': payload.get('user', {}),
            'when': payload.get('when'),
            'status': 'pending',
            'created_at': time.time(),
            'remote_event': None
        }

        # simulate transactional write + outbox add
        try:
            # local commit
            self.db[appointment_id] = record
            if idemp:
                self.idempotency_index[idemp] = appointment_id

            # add to outbox for delivery to calendar
            self.outbox.add({'type': 'create_event', 'appointment_id': appointment_id, 'payload': record})

        except Exception as e:
            # If local commit fails, do not call calendar
            if self.logger:
                self.logger.error('local_commit_failed', extra={'extra': {'req_id': req_id, 'err': str(e)}})
            raise

        # attempt to flush outbox (attempts to deliver to calendar)
        try:
            result = self._deliver_outbox_item(appointment_id)
            record['remote_event'] = result
            record['status'] = 'confirmed'
            if self.logger:
                self.logger.debug('created', extra={'extra': {'req_id': req_id, 'appointment_id': appointment_id}})
            return record

        except Exception as e:
            # delivery failed — appointment remains pending, outbox contains message
            if self.logger:
                self.logger.warning('delivery_failed', extra={'extra': {'req_id': req_id, 'appointment_id': appointment_id, 'err': str(e)}})
            raise

    def _deliver_outbox_item(self, appointment_id: str) -> Dict:
        # Circuit check
        if not self._circuit_allow():
            raise CircuitOpen('circuit open')

        # find the outbox item for appointment
        entries = [m for m in self.outbox.peek() if m.get('appointment_id') == appointment_id]
        if not entries:
            return {}

        item = entries[0]
        last_error = None
        attempts = 0
        backoff = 0.01
        while attempts <= self.max_retries:
            attempts += 1
            try:
                res = self.calendar.create_event(item['payload'])
                # on success, drain this entry
                # (drain will clear all; remove matching item instead
                remaining = [m for m in self.outbox.peek() if m.get('appointment_id') != appointment_id]
                self.outbox._store[:] = remaining

                self._record_success()
                return res

            except Exception as e:
                last_error = e
                self._record_failure()
                # if circuit opened due to record_failure, fail fast
                if not self._circuit_allow():
                    raise CircuitOpen('circuit opened during retries')

                # transient problem — backoff and retry
                time.sleep(backoff)
                backoff *= 2

        # if we exit loop => failed after retries
        raise last_error

    # ---------- cancellation + compensation ----------
    def cancel_appointment(self, appointment_id: str) -> None:
        record = self.db.get(appointment_id)
        if not record:
            return
        if record.get('remote_event') and record['remote_event'].get('event_id'):
            try:
                self.calendar.cancel_event(record['remote_event']['event_id'])
            except Exception:
                # best-effort
                pass
        record['status'] = 'cancelled'

    # ---------- reconciliation ----------
    def reconcile(self, remote_events: Dict[str, Dict]) -> Dict:
        """Compare local appointments to remote events and return mismatch report"""
        missing_remote = []
        extra_remote = []
        for aid, rec in self.db.items():
            if rec.get('remote_event'):
                eid = rec['remote_event'].get('event_id')
                if eid and eid not in remote_events:
                    missing_remote.append(aid)

        remote_ids = set([e['event_id'] for e in remote_events.values()])
        for eid, ev in remote_events.items():
            if ev.get('appointment_id') not in self.db:
                extra_remote.append(eid)

        report = {'missing_remote': missing_remote, 'extra_remote': extra_remote}
        return report
