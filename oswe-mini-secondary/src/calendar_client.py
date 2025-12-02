from typing import Dict

class CalendarClient:
    """Abstract calendar client interface. Implementations should raise
    exceptions for transient errors so the caller can retry.
    """
    def create_event(self, appointment: Dict) -> Dict:
        """Creates an event in an external calendar.

        Returns a dict with at least: {"event_id": str}
        """
        raise NotImplementedError

    def cancel_event(self, event_id: str) -> None:
        """Cancel an event previously created."""
        raise NotImplementedError
