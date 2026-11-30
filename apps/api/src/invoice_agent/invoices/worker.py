import asyncio
import contextlib
import logging
from typing import Protocol

from invoice_agent.invoices.records import DocumentRecord

log = logging.getLogger(__name__)


class Queue(Protocol):
    async def process_next(self) -> DocumentRecord | None: ...

    async def requeue_stuck(self) -> int: ...


class Worker:
    def __init__(self, queue: Queue, *, concurrency: int = 2, idle_delay: float = 1.0) -> None:
        self._queue = queue
        self._concurrency = concurrency
        self._idle_delay = idle_delay
        self._stopping = asyncio.Event()
        self._nudged = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        self._stopping.clear()
        self._task = asyncio.create_task(self._run(), name="document-worker")

    def wake(self) -> None:
        self._nudged.set()

    async def stop(self, timeout: float = 30.0) -> None:
        if self._task is None:
            return
        self._stopping.set()
        self._nudged.set()
        try:
            await asyncio.wait_for(self._task, timeout)
        except TimeoutError:
            log.warning("worker did not finish within %s seconds, in-flight documents were cancelled", timeout)
        self._task = None

    async def _run(self) -> None:
        requeued = await self._queue.requeue_stuck()
        if requeued:
            log.info("returned %d interrupted documents to the queue", requeued)
        async with asyncio.TaskGroup() as group:
            for number in range(self._concurrency):
                group.create_task(self._consume(), name=f"document-consumer-{number}")

    async def _consume(self) -> None:
        while not self._stopping.is_set():
            try:
                document = await self._queue.process_next()
            except Exception:
                log.exception("processing a document failed")
                document = None

            if document is None:
                await self._pause()
            else:
                log.info("document %s finished as %s", document.id, document.status)

    async def _pause(self) -> None:
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(self._nudged.wait(), self._idle_delay)
        self._nudged.clear()
