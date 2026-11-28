import asyncio
import uuid
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.invoices.errors import DocumentNotFound, FileTooLarge, NotAPdf
from invoice_agent.invoices.service import DocumentService
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_agent.storage.files import LocalFileStore

PDF = b"%PDF-1.7 invoice INV-1042"


@pytest.fixture
def files(tmp_path: Path) -> LocalFileStore:
    return LocalFileStore(tmp_path)


def service(session: AsyncSession, files: LocalFileStore) -> DocumentService:
    return DocumentService(session, files, max_upload_bytes=1024)


async def test_stores_the_file_and_queues_the_document(session: AsyncSession, files: LocalFileStore) -> None:
    submission = await service(session, files).submit("inv-1042.pdf", PDF)

    assert submission.created
    assert submission.document.status is DocumentStatus.QUEUED
    assert await files.load(submission.document.storage_key) == PDF


async def test_returns_the_existing_document_for_the_same_file(session: AsyncSession, files: LocalFileStore) -> None:
    first = await service(session, files).submit("inv-1042.pdf", PDF)

    second = await service(session, files).submit("renamed-copy.pdf", PDF)

    assert not second.created
    assert second.document.id == first.document.id


async def test_refuses_files_that_are_not_pdf(session: AsyncSession, files: LocalFileStore) -> None:
    with pytest.raises(NotAPdf, match=r"invoice.docx is not a PDF"):
        await service(session, files).submit("invoice.docx", b"PK\x03\x04 word document")


async def test_refuses_files_over_the_limit(session: AsyncSession, files: LocalFileStore) -> None:
    with pytest.raises(FileTooLarge):
        await service(session, files).submit("huge.pdf", PDF + b"0" * 2048)


async def test_reports_an_unknown_document(session: AsyncSession, files: LocalFileStore) -> None:
    with pytest.raises(DocumentNotFound):
        await service(session, files).get(uuid.uuid4())


async def test_two_simultaneous_uploads_of_one_file_create_one_document(
    committed_sessions: async_sessionmaker[AsyncSession], files: LocalFileStore
) -> None:
    async def upload() -> tuple[bool, uuid.UUID]:
        async with committed_sessions() as session:
            submission = await service(session, files).submit("inv-1042.pdf", PDF)
            return submission.created, submission.document.id

    results = await asyncio.gather(upload(), upload())

    assert sorted(created for created, _ in results) == [False, True]
    assert results[0][1] == results[1][1]
