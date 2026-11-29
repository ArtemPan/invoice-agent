import asyncio
import uuid
from datetime import date

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.accounts.users import UserKind
from invoice_agent.extraction.pipeline import ExtractionPipeline
from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.invoices.errors import DocumentNotFound
from invoice_agent.invoices.processing import DocumentProcessor
from invoice_agent.invoices.service import DocumentService
from invoice_agent.invoices.statuses import DocumentKind, DocumentStatus
from invoice_agent.llm.fake import FakeReader
from invoice_agent.storage.documents import DocumentRepository
from invoice_agent.storage.files import FileStore
from tests.doubles import MemoryFileStore
from tests.factories import add_user, invoice_payload, make_invoice

PDF = b"%PDF-1.7 invoice INV-1042"


@pytest.fixture
def files() -> MemoryFileStore:
    return MemoryFileStore()


def processor(sessions: async_sessionmaker[AsyncSession], files: FileStore, reader: FakeReader) -> DocumentProcessor:
    return DocumentProcessor(sessions, files, ExtractionPipeline(reader), today=lambda: date(2026, 11, 28))


async def submit(sessions: async_sessionmaker[AsyncSession], files: FileStore, content: bytes = PDF) -> None:
    async with sessions() as session:
        owner = await add_user(session, UserKind.SYSTEM)
        await DocumentService(session, files, owner, max_upload_bytes=10_000).submit("inv.pdf", content)


async def test_processes_the_next_queued_document(
    committed_sessions: async_sessionmaker[AsyncSession], files: MemoryFileStore
) -> None:
    await submit(committed_sessions, files)

    processed = await processor(committed_sessions, files, FakeReader(invoice_payload())).process_next()

    assert processed is not None
    assert processed.status is DocumentStatus.VALID
    assert processed.invoice == make_invoice()


async def test_returns_nothing_when_the_queue_is_empty(
    committed_sessions: async_sessionmaker[AsyncSession], files: MemoryFileStore
) -> None:
    assert await processor(committed_sessions, files, FakeReader()).process_next() is None


async def test_reprocesses_a_document_on_request(
    committed_sessions: async_sessionmaker[AsyncSession], files: MemoryFileStore
) -> None:
    await submit(committed_sessions, files)
    reader = FakeReader(ReadPayload(kind=DocumentKind.OTHER), invoice_payload())
    first = await processor(committed_sessions, files, reader).process_next()
    assert first is not None and first.status is DocumentStatus.REJECTED

    again = await processor(committed_sessions, files, reader).process(first.id)

    assert again.status is DocumentStatus.VALID
    assert again.attempts == 2


async def test_fails_a_document_whose_file_is_missing(committed_sessions: async_sessionmaker[AsyncSession]) -> None:
    await submit(committed_sessions, MemoryFileStore())

    processed = await processor(committed_sessions, MemoryFileStore(), FakeReader()).process_next()

    assert processed is not None
    assert (processed.status, processed.error) == (DocumentStatus.FAILED, "the stored file is missing")


async def test_requeues_documents_interrupted_by_a_crash(
    committed_sessions: async_sessionmaker[AsyncSession], files: MemoryFileStore
) -> None:
    await submit(committed_sessions, files)
    async with committed_sessions.begin() as session:
        await DocumentRepository(session).claim_next_queued()

    assert await processor(committed_sessions, files, FakeReader()).requeue_stuck() == 1


async def test_waits_for_the_worker_instead_of_processing_a_document_twice(
    committed_sessions: async_sessionmaker[AsyncSession], files: MemoryFileStore
) -> None:
    await submit(committed_sessions, files)
    async with committed_sessions.begin() as session:
        taken_by_worker = await DocumentRepository(session).claim_next_queued()
    assert taken_by_worker is not None
    reader = FakeReader(invoice_payload())
    cli = DocumentProcessor(committed_sessions, files, ExtractionPipeline(reader), poll_interval=0.01)

    waiting = asyncio.create_task(cli.process(taken_by_worker.id))
    await asyncio.sleep(0.05)
    assert not waiting.done()
    async with committed_sessions.begin() as session:
        await DocumentRepository(session).mark_failed(taken_by_worker.id, "finished by the worker")

    result = await asyncio.wait_for(waiting, timeout=1)

    assert (result.status, result.error) == (DocumentStatus.FAILED, "finished by the worker")
    assert reader.calls == []


async def test_reports_an_unknown_document_on_request(committed_sessions: async_sessionmaker[AsyncSession]) -> None:
    with pytest.raises(DocumentNotFound):
        await processor(committed_sessions, MemoryFileStore(), FakeReader()).process(uuid.uuid4())


async def test_flags_an_invoice_that_was_already_received(
    committed_sessions: async_sessionmaker[AsyncSession], files: MemoryFileStore
) -> None:
    await submit(committed_sessions, files, b"%PDF-original")
    await submit(committed_sessions, files, b"%PDF-scan of the same invoice")
    reader = FakeReader(invoice_payload(), invoice_payload())
    worker = processor(committed_sessions, files, reader)

    first = await worker.process_next()
    second = await worker.process_next()

    assert first is not None and second is not None
    assert first.status is DocumentStatus.VALID
    assert second.status is DocumentStatus.NEEDS_REVIEW
    assert [issue.code for issue in second.issues] == ["possible_duplicate"]
