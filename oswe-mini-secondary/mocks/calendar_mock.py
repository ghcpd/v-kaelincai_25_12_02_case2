import time
from typing import Dict


class CalendarSuccessMock:
    def __init__(self):
        self.events = {}

    def create_event(self, appointment: Dict) -> Dict:
        event_id = f"evt-{len(self.events)+1}"
        ev = {'event_id': event_id, 'appointment_id': appointment['appointment_id']}
        self.events[event_id] = ev
        return ev

    def cancel_event(self, event_id: str) -> None:
        if event_id in self.events:
            del self.events[event_id]


class CalendarTransientFailureMock:
    """First N attempts fail with transient error, then succeed."""
    def __init__(self, fail_times=2):
        self.events = {}
        self.fail_times = fail_times
        self.calls = 0

    def create_event(self, appointment: Dict) -> Dict:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError('transient network error')
        event_id = f"evt-{len(self.events)+1}"
        ev = {'event_id': event_id, 'appointment_id': appointment['appointment_id']}
        self.events[event_id] = ev
        return ev

    def cancel_event(self, event_id: str) -> None:
        if event_id in self.events:
            del self.events[event_id]


class CalendarTimeoutMock:
    def __init__(self):
        self.events = {}

    def create_event(self, appointment: Dict) -> Dict:
        # simulate a long blocking operation
        time.sleep(0.5)
        raise TimeoutError('calendar timeout')

    def cancel_event(self, event_id: str) -> None:
        raise TimeoutError('cancel timeout')


class CalendarPartialSuccessThenLocalStoreFailMock(CalendarSuccessMock):
    """Create succeeds but local commit simulated as failing afterwards; we model this by returning success
    and tests will simulate local commit failure by removing db entry.
    """
    pass
