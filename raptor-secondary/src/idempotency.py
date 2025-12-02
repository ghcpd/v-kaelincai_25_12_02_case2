import asyncio
from datetime import datetime, timedelta
from typing import Dict, Optional, Any

from .models import IdempotencyRecord
from .logger import get_logger

logger = get_logger(__name__)


class InMemoryIdempotencyStore:
    def __init__(self, ttl_seconds: int = 24 * 3600):
        self._store: Dict[str, IdempotencyRecord] = {}
        self._lock = asyncio.Lock()
        self._ttl = timedelta(seconds=ttl_seconds)

    async def put_if_absent(self, key: str, response: Dict[str, Any]) -> IdempotencyRecord:
        async with self._lock:
            existing = self._store.get(key)
            now = datetime.utcnow()
            if existing and now - existing.created_at < self._ttl:
                logger.info("idempotency_hit", key=key)
                return existing
            record = IdempotencyRecord(key=key, created_at=now, response=response)
            self._store[key] = record
            logger.info("idempotency_store", key=key)
            return record

    async def get(self, key: str) -> Optional[IdempotencyRecord]:
        async with self._lock:
            record = self._store.get(key)
            if not record:
                return None
            if datetime.utcnow() - record.created_at > self._ttl:
                self._store.pop(key, None)
                return None
            return record
