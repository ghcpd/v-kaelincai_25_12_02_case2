from typing import Dict, List
import threading


class Outbox:
    """Thread-safe in-memory outbox."""

    def __init__(self):
        self._lock = threading.Lock()
        self._events: List[Dict] = []

    def add(self, event: Dict):
        with self._lock:
            self._events.append(event)

    def drain(self) -> List[Dict]:
        with self._lock:
            events = list(self._events)
            self._events.clear()
            return events
