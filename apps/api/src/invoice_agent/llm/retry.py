import asyncio
import random
from collections.abc import Awaitable, Callable


async def with_retry[T](
    call: Callable[[], Awaitable[T]],
    *,
    is_retryable: Callable[[Exception], bool],
    attempts: int = 3,
    base_delay: float = 1.0,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> T:
    for attempt in range(1, attempts + 1):
        try:
            return await call()
        except Exception as error:
            if attempt == attempts or not is_retryable(error):
                raise
            await sleep(base_delay * 2 ** (attempt - 1) + random.uniform(0, base_delay))
    raise AssertionError("attempts must be at least 1")
