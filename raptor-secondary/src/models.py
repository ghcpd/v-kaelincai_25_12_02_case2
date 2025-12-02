from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any


class AppointmentState(str, Enum):
    REQUESTED = "REQUESTED"
    RESERVED = "RESERVED"
    CONFIRMED = "CONFIRMED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


def parse_datetime(dt_str: str) -> datetime:
    # Support ISO8601 with optional 'Z'
    if dt_str.endswith("Z"):
        dt_str = dt_str.replace("Z", "+00:00")
    return datetime.fromisoformat(dt_str)


@dataclass
class Slot:
    start_at: datetime
    end_at: datetime
    timezone: str

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Slot":
        start = parse_datetime(data["start_at"])
        end = parse_datetime(data["end_at"])
        if end <= start:
            raise ValueError("end_at must be after start_at")
        return cls(start_at=start, end_at=end, timezone=data["timezone"])


@dataclass
class Customer:
    id: str
    name: str
    email: str

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Customer":
        # Very light email validation
        if "@" not in data["email"]:
            raise ValueError("invalid email")
        return cls(id=data["id"], name=data["name"], email=data["email"])


@dataclass
class AppointmentCreateRequest:
    tenant_id: str
    client_token: str
    customer: Customer
    provider_id: str
    slot: Slot
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AppointmentCreateRequest":
        if len(data.get("client_token", "")) > 128:
            raise ValueError("client_token too long")
        return cls(
            tenant_id=data["tenant_id"],
            client_token=data["client_token"],
            customer=Customer.from_dict(data["customer"]),
            provider_id=data["provider_id"],
            slot=Slot.from_dict(data["slot"]),
            metadata=data.get("metadata", {}),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "client_token": self.client_token,
            "customer": self.customer.__dict__,
            "provider_id": self.provider_id,
            "slot": {
                "start_at": self.slot.start_at.isoformat(),
                "end_at": self.slot.end_at.isoformat(),
                "timezone": self.slot.timezone,
            },
            "metadata": self.metadata,
        }


@dataclass
class Appointment:
    appointment_id: str
    tenant_id: str
    state: AppointmentState
    customer_id: str
    provider_id: str
    slot_start: datetime
    slot_end: datetime
    timezone: str
    idempotency_key: str
    version: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    reason_code: Optional[str] = None
    error_code: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "appointment_id": self.appointment_id,
            "tenant_id": self.tenant_id,
            "state": self.state.value,
            "customer_id": self.customer_id,
            "provider_id": self.provider_id,
            "slot_start": self.slot_start.isoformat(),
            "slot_end": self.slot_end.isoformat(),
            "timezone": self.timezone,
            "idempotency_key": self.idempotency_key,
            "version": self.version,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "reason_code": self.reason_code,
            "error_code": self.error_code,
        }


@dataclass
class IdempotencyRecord:
    key: str
    created_at: datetime
    response: Dict[str, Any]


@dataclass
class OutboxEvent:
    event_id: str
    aggregate_type: str
    aggregate_id: str
    event_type: str
    payload: Dict[str, Any]
    headers: Dict[str, Any]
    created_at: datetime
    published_at: Optional[datetime] = None
    retry_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "aggregate_type": self.aggregate_type,
            "aggregate_id": self.aggregate_id,
            "event_type": self.event_type,
            "payload": self.payload,
            "headers": self.headers,
            "created_at": self.created_at.isoformat(),
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "retry_count": self.retry_count,
        }
