from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Optional, List


class AppointmentState(str, Enum):
    INIT = "INIT"
    VALIDATED = "VALIDATED"
    SLOT_RESERVED = "SLOT_RESERVED"
    CONFIRMED = "CONFIRMED"
    NOTIFIED = "NOTIFIED"
    FAILED = "FAILED"
    COMPENSATED = "COMPENSATED"


@dataclass
class AppointmentRequest:
    request_id: str
    idempotency_key: str
    customer_id: str
    provider_id: str
    slot_id: str
    metadata: Dict[str, str] = field(default_factory=dict)


@dataclass
class Appointment:
    appointment_id: str
    request_id: str
    state: AppointmentState
    slot_id: str
    customer_id: str
    provider_id: str
    history: List[Dict[str, str]] = field(default_factory=list)

    def transition(self, state: AppointmentState, reason: str, payload: Optional[Dict[str, str]] = None):
        self.state = state
        entry = {"state": state, "reason": reason}
        if payload:
            entry.update(payload)
        self.history.append(entry)


class AppointmentStateMachine:
    def __init__(self, appointment: Appointment):
        self.appointment = appointment

    def apply(self, event: str, payload: Optional[Dict[str, str]] = None):
        """
        Simple unified state machine for booking lifecycle.
        Events:
          - validate_ok
          - reserve_ok
          - reserve_failed
          - confirm_ok
          - notify_ok
          - notify_failed
          - timeout
        """
        a = self.appointment
        if event == "validate_ok" and a.state == AppointmentState.INIT:
            a.transition(AppointmentState.VALIDATED, "validated")
        elif event == "reserve_ok" and a.state == AppointmentState.VALIDATED:
            a.transition(AppointmentState.SLOT_RESERVED, "slot reserved", payload)
        elif event == "reserve_failed" and a.state in {AppointmentState.VALIDATED, AppointmentState.INIT}:
            a.transition(AppointmentState.FAILED, "reservation failed", payload)
        elif event == "confirm_ok" and a.state == AppointmentState.SLOT_RESERVED:
            a.transition(AppointmentState.CONFIRMED, "confirmation written", payload)
        elif event == "notify_ok" and a.state == AppointmentState.CONFIRMED:
            a.transition(AppointmentState.NOTIFIED, "customer notified", payload)
        elif event == "notify_failed" and a.state == AppointmentState.CONFIRMED:
            a.transition(AppointmentState.FAILED, "notification failed", payload)
        elif event == "timeout":
            a.transition(AppointmentState.FAILED, "timeout", payload)
        elif event == "compensated":
            a.transition(AppointmentState.COMPENSATED, "compensation executed", payload)
        else:
            a.transition(AppointmentState.FAILED, f"invalid_transition:{event}", payload)

        return a.state
