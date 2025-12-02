import asyncio
import random
from typing import Callable, Awaitable, Any

from .logger import get_logger

logger = get_logger(__name__)


async def retry_async(
    func: Callable[..., Awaitable[Any]],
    *args,
    retries: int = 3,
    backoff_base: float = 0.1,
    backoff_factor: float = 2.0,
    jitter: float = 0.1,
    timeout: float = None,
    **kwargs,
) -> Any:
    """
    Retry an async function with exponential backoff and optional timeout.
    Raises the last exception on failure.
    """
    attempt = 0
    while True:
        try:
            if timeout:
                return await asyncio.wait_for(func(*args, **kwargs), timeout)
            return await func(*args, **kwargs)
        except Exception as ex:
            attempt += 1
            logger.info("retry_attempt", attempt=attempt, err=str(ex))
            if attempt > retries:
                raise
            delay = backoff_base * (backoff_factor ** (attempt - 1))
            delay += random.uniform(0, jitter)
            await asyncio.sleep(delay)
