import asyncio
import time
from collections.abc import Awaitable, Callable

from invoice_agent.llm.document import Document
from invoice_agent.llm.reader import DocumentReader, Feedback, ReadResult


class ThrottledReader:
    def __init__(
        self,
        reader: DocumentReader,
        requests_per_minute: int,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._reader = reader
        self._interval = 60 / requests_per_minute
        self._clock = clock
        self._sleep = sleep
        self._lock = asyncio.Lock()
        self._next_slot = 0.0

    async def read(self, document: Document, feedback: Feedback | None = None) -> ReadResult:
        async with self._lock:
            wait = self._next_slot - self._clock()
            if wait > 0:
                await self._sleep(wait)
            self._next_slot = max(self._clock(), self._next_slot) + self._interval
        return await self._reader.read(document, feedback)
