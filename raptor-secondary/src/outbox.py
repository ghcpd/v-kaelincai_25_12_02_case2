import asyncio
from datetime import datetime
from typing import List
from uuid import uuid4

from .models import OutboxEvent
from .logger import get_logger

logger = get_logger(__name__)


class InMemoryOutbox:
    def __init__(self):
        self._events: List[OutboxEvent] = []
        self._lock = asyncio.Lock()

    async def add_event(self, aggregate_type: str, aggregate_id: str, event_type: str, payload: dict, headers: dict):
        async with self._lock:
            event = OutboxEvent(
                event_id=str(uuid4()),
                aggregate_type=aggregate_type,
                aggregate_id=aggregate_id,
                event_type=event_type,
                payload=payload,
                headers=headers,
                created_at=datetime.utcnow(),
            )
            self._events.append(event)
            logger.info("outbox_event_added", event_type=event_type, aggregate_id=aggregate_id)
            return event

    async def publish_all(self):
        async with self._lock:
            for event in self._events:
                if event.published_at is None:
                    # simulate publish success
                    event.published_at = datetime.utcnow()
                    logger.info("outbox_event_published", event_id=event.event_id)

    async def get_events(self) -> List[OutboxEvent]:
        async with self._lock:
            return list(self._events)
