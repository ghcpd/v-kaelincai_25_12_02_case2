import asyncio
from uuid import uuid4
from typing import Optional


class AvailabilityMock:
    def __init__(self, failures_before_success: int = 0, delay_seconds: float = 0.0):
        self.failures_before_success = failures_before_success
        self.delay_seconds = delay_seconds
        self.calls = 0
        self.released = []

    async def reserve_slot(self, tenant_id: str, provider_id: str, slot) -> str:
        self.calls += 1
        if self.delay_seconds:
            await asyncio.sleep(self.delay_seconds)
        if self.calls <= self.failures_before_success:
            raise RuntimeError("availability unavailable")
        return f"resv_{uuid4()}"

    async def release_slot(self, reservation_id: str):
        self.released.append(reservation_id)
        return True


class CalendarMock:
    def __init__(self, failures_before_success: int = 0, delay_seconds: float = 0.0):
        self.failures_before_success = failures_before_success
        self.delay_seconds = delay_seconds
        self.calls = 0
        self.cancellations = []

    async def create_event(self, tenant_id: str, provider_id: str, slot, payload) -> str:
        self.calls += 1
        if self.delay_seconds:
            await asyncio.sleep(self.delay_seconds)
        if self.calls <= self.failures_before_success:
            raise RuntimeError("calendar failure")
        return f"evt_{uuid4()}"

    async def cancel_event(self, event_id: str):
        self.cancellations.append(event_id)
        return True


class NotificationMock:
    def __init__(self, failures_before_success: int = 0, delay_seconds: float = 0.0):
        self.failures_before_success = failures_before_success
        self.delay_seconds = delay_seconds
        self.calls = 0

    async def send_confirmation(self, appointment_id: str, payload: dict) -> bool:
        self.calls += 1
        if self.delay_seconds:
            await asyncio.sleep(self.delay_seconds)
        if self.calls <= self.failures_before_success:
            raise RuntimeError("notification failure")
        return True
