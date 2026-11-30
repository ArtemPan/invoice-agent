import asyncio
import uuid
from datetime import UTC, datetime

import pytest

from invoice_agent.invoices.records import DocumentRecord
from invoice_agent.invoices.statuses import DocumentOrigin, DocumentStatus
from invoice_agent.invoices.worker import Worker


def record() -> DocumentRecord:
    return DocumentRecord(
        id=uuid.uuid4(),
        owner_id=uuid.uuid4(),
        filename="inv.pdf",
        sha256="0" * 64,
        size_bytes=1,
        storage_key="inv.pdf",
        status=DocumentStatus.VALID,
        origin=DocumentOrigin.UPLOAD,
        attempts=1,
        created_at=datetime.now(UTC),
    )


class FakeQueue:
    def __init__(self, jobs: int, *, seconds_per_job: float = 0.0, failures: int = 0) -> None:
        self.waiting = jobs
        self.seconds_per_job = seconds_per_job
        self.failures = failures
        self.finished = 0
        self.in_flight = 0
        self.most_in_flight = 0
        self.requeue_calls = 0
        self.drained = asyncio.Event()

    async def requeue_stuck(self) -> int:
        self.requeue_calls += 1
        return 0

    async def process_next(self) -> DocumentRecord | None:
        if self.failures:
            self.failures -= 1
            raise RuntimeError("database went away")
        if self.waiting == 0:
            self.drained.set()
            return None
        self.waiting -= 1
        self.in_flight += 1
        self.most_in_flight = max(self.most_in_flight, self.in_flight)
        try:
            await asyncio.sleep(self.seconds_per_job)
        finally:
            self.in_flight -= 1
        self.finished += 1
        return record()


async def run_until_drained(worker: Worker, queue: FakeQueue) -> None:
    worker.start()
    await asyncio.wait_for(queue.drained.wait(), timeout=2)
    await worker.stop()


async def test_processes_everything_in_the_queue_then_stops_cleanly() -> None:
    queue = FakeQueue(jobs=5)

    await run_until_drained(Worker(queue, idle_delay=0.01), queue)

    assert queue.finished == 5
    assert queue.requeue_calls == 1


async def test_never_runs_more_documents_at_once_than_allowed() -> None:
    queue = FakeQueue(jobs=6, seconds_per_job=0.02)

    await run_until_drained(Worker(queue, concurrency=2, idle_delay=0.01), queue)

    assert queue.most_in_flight == 2


async def test_keeps_going_after_an_unexpected_error(caplog: pytest.LogCaptureFixture) -> None:
    queue = FakeQueue(jobs=2, failures=1)

    await run_until_drained(Worker(queue, concurrency=1, idle_delay=0.01), queue)

    assert queue.finished == 2
    assert "processing a document failed" in caplog.text


async def test_wakes_at_once_when_told_a_document_was_queued() -> None:
    queue = FakeQueue(jobs=0)
    worker = Worker(queue, concurrency=1, idle_delay=60)
    worker.start()
    await asyncio.wait_for(queue.drained.wait(), timeout=1)
    queue.drained.clear()

    queue.waiting = 1
    worker.wake()
    await asyncio.wait_for(queue.drained.wait(), timeout=1)
    await asyncio.wait_for(worker.stop(), timeout=1)

    assert queue.finished == 1


async def test_stop_lets_the_current_document_finish() -> None:
    queue = FakeQueue(jobs=1, seconds_per_job=0.1)
    worker = Worker(queue, concurrency=1, idle_delay=0.01)
    worker.start()
    await asyncio.sleep(0.02)

    await worker.stop()

    assert queue.finished == 1


async def test_stop_gives_up_on_a_document_that_hangs() -> None:
    queue = FakeQueue(jobs=1, seconds_per_job=60)
    worker = Worker(queue, concurrency=1)
    worker.start()
    await asyncio.sleep(0.02)

    await asyncio.wait_for(worker.stop(timeout=0.05), timeout=1)

    assert queue.finished == 0
    assert queue.in_flight == 0
