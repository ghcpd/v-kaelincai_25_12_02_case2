from typing import Dict, Any
import threading


class IdempotencyStore:
    """In-memory idempotency store keyed by idempotency_key."""

    def __init__(self):
        self._lock = threading.Lock()
        self._store: Dict[str, Any] = {}

    def get_or_set(self, key: str, value_factory):
        with self._lock:
            if key in self._store:
                return self._store[key], True
            value = value_factory()
            self._store[key] = value
            return value, False
