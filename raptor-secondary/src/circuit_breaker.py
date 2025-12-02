import time
from typing import Callable, Awaitable, Any

from .logger import get_logger

logger = get_logger(__name__)


class CircuitOpen(Exception):
    pass


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 3, reset_timeout: float = 5.0):
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.failure_count = 0
        self.state = "closed"  # closed | open | half_open
        self.opened_at = None

    async def call(self, func: Callable[..., Awaitable[Any]], *args, **kwargs) -> Any:
        now = time.time()
        if self.state == "open":
            if now - self.opened_at < self.reset_timeout:
                logger.info("circuit_open", breaker_state=self.state)
                raise CircuitOpen("Circuit is open")
            else:
                self.state = "half_open"
                self.failure_count = 0

        try:
            result = await func(*args, **kwargs)
        except Exception as ex:
            self.failure_count += 1
            logger.info("dependency_failure", breaker_state=self.state, failure_count=self.failure_count, err=str(ex))
            if self.failure_count >= self.failure_threshold:
                self.state = "open"
                self.opened_at = time.time()
            raise
        else:
            if self.state == "half_open":
                # success closes the breaker
                self.state = "closed"
                self.failure_count = 0
            return result

    async def __call__(self, func: Callable[..., Awaitable[Any]], *args, **kwargs) -> Any:
        return await self.call(func, *args, **kwargs)
