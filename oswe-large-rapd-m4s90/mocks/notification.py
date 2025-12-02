import time


class NotificationServiceMock:
    def __init__(self, fail_times: int = 0, delay_ms: int = 0):
        self.fail_times = fail_times
        self.delay_ms = delay_ms
        self._counter = 0

    def send(self, appointment_id: str, customer_id: str) -> bool:
        if self.delay_ms:
            time.sleep(self.delay_ms / 1000.0)
        if self._counter < self.fail_times:
            self._counter += 1
            return False
        return True
