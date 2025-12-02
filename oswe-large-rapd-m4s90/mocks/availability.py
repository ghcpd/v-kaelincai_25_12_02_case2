from typing import Dict, Optional
import time


class AvailabilityServiceMock:
    def __init__(self, slots: Dict[str, str], fail_once: bool = False, delay_ms: int = 0):
        self.slots = slots  # slot_id -> provider_id
        self.fail_once = fail_once
        self._failed = False
        self.delay_ms = delay_ms

    def reserve(self, slot_id: str, provider_id: str) -> bool:
        if self.delay_ms:
            time.sleep(self.delay_ms / 1000.0)
        if self.fail_once and not self._failed:
            self._failed = True
            return False
        return self.slots.get(slot_id) == provider_id

    def release(self, slot_id: str):
        # No-op for mock; real impl would mark slot available
        return True
