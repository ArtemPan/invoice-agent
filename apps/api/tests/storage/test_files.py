from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.accounts.users import CLI_USER_ID
from invoice_agent.storage.documents import DocumentRepository
from invoice_agent.storage.files import DatabaseFileStore, StoredFileRepository
from invoice_agent.storage.tables import StoredFileRow


async def test_saves_and_loads_bytes(committed_sessions: async_sessionmaker[AsyncSession]) -> None:
    store = DatabaseFileStore(committed_sessions)

    await store.save("abc123.pdf", b"%PDF-1.7 body")

    assert await store.load("abc123.pdf") == b"%PDF-1.7 body"


async def test_keeps_the_first_copy_of_a_content_addressed_file(session: AsyncSession) -> None:
    files = StoredFileRepository(session)
    await files.save("abc123.pdf", b"first")

    await files.save("abc123.pdf", b"first")

    assert await files.load("abc123.pdf") == b"first"


async def test_reports_a_missing_file(session: AsyncSession) -> None:
    with pytest.raises(FileNotFoundError):
        await StoredFileRepository(session).load("missing.pdf")


async def test_deletes_old_files_that_no_document_uses(session: AsyncSession) -> None:
    files = StoredFileRepository(session)
    for key in ("used.pdf", "orphan.pdf", "fresh-orphan.pdf"):
        await files.save(key, b"%PDF-")
    await DocumentRepository(session).add(
        owner_id=CLI_USER_ID, filename="used.pdf", sha256="u" * 64, size_bytes=5, storage_key="used.pdf"
    )
    two_hours_ago = datetime.now(UTC) - timedelta(hours=2)
    await session.execute(
        update(StoredFileRow).where(StoredFileRow.key != "fresh-orphan.pdf").values(created_at=two_hours_ago)
    )

    removed = await files.delete_orphans(created_before=datetime.now(UTC) - timedelta(hours=1))

    assert removed == 1
    assert await files.load("used.pdf") == b"%PDF-"
    assert await files.load("fresh-orphan.pdf") == b"%PDF-"
    with pytest.raises(FileNotFoundError):
        await files.load("orphan.pdf")
