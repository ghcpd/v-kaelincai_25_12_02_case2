class PaymentServiceMock:
    def __init__(self, should_fail: bool = False):
        self.should_fail = should_fail

    def capture(self, appointment_id: str, customer_id: str) -> bool:
        return not self.should_fail
