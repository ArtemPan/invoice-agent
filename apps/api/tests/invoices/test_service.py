import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.accounts.users import User, UserKind
from invoice_agent.invoices.errors import DemoLimitReached, DocumentNotFound, FileTooLarge, NotAPdf, UploadLimitReached
from invoice_agent.invoices.limits import UploadLimits
from invoice_agent.invoices.service import DocumentService
from invoice_agent.invoices.statuses import DocumentOrigin, DocumentStatus
from invoice_agent.storage.tables import DocumentRow
from tests.doubles import MemoryFileStore
from tests.factories import add_user

PDF = b"%PDF-1.7 invoice INV-1042"
LIMITS = UploadLimits(guest_total=2, member_daily=3, daily_cap=5)


@pytest.fixture
def files() -> MemoryFileStore:
    return MemoryFileStore()


def service(session: AsyncSession, files: MemoryFileStore, owner: User) -> DocumentService:
    return DocumentService(session, files, owner, max_upload_bytes=1024, limits=LIMITS)


def pdf(number: int) -> bytes:
    return f"%PDF-1.7 invoice {number}".encode()


async def upload_many(documents: DocumentService, count: int, start: int = 0) -> None:
    for number in range(start, start + count):
        await documents.submit(f"{number}.pdf", pdf(number))


async def test_stores_the_file_and_queues_the_document(
    session: AsyncSession, files: MemoryFileStore, owner: User
) -> None:
    submission = await service(session, files, owner).submit("inv-1042.pdf", PDF)

    assert submission.created
    assert submission.document.status is DocumentStatus.QUEUED
    assert submission.document.origin is DocumentOrigin.UPLOAD
    assert submission.document.owner_id == owner.id
    assert files.files[submission.document.storage_key] == PDF


async def test_returns_the_existing_document_for_the_same_file(
    session: AsyncSession, files: MemoryFileStore, owner: User
) -> None:
    first = await service(session, files, owner).submit("inv-1042.pdf", PDF)

    second = await service(session, files, owner).submit("renamed-copy.pdf", PDF)

    assert not second.created
    assert second.document.id == first.document.id


async def test_two_users_can_upload_the_same_file(session: AsyncSession, files: MemoryFileStore, owner: User) -> None:
    other = await add_user(session)

    mine = await service(session, files, owner).submit("inv.pdf", PDF)
    theirs = await service(session, files, other).submit("inv.pdf", PDF)

    assert theirs.created
    assert mine.document.id != theirs.document.id
    assert mine.document.storage_key == theirs.document.storage_key


async def test_refuses_files_that_are_not_pdf(session: AsyncSession, files: MemoryFileStore, owner: User) -> None:
    with pytest.raises(NotAPdf, match=r"invoice.docx is not a PDF"):
        await service(session, files, owner).submit("invoice.docx", b"PK\x03\x04 word document")


async def test_refuses_files_over_the_limit(session: AsyncSession, files: MemoryFileStore, owner: User) -> None:
    with pytest.raises(FileTooLarge):
        await service(session, files, owner).submit("huge.pdf", PDF + b"0" * 2048)


async def test_hides_documents_of_other_users(session: AsyncSession, files: MemoryFileStore, owner: User) -> None:
    other = await add_user(session)
    theirs = await service(session, files, other).submit("inv.pdf", PDF)

    with pytest.raises(DocumentNotFound):
        await service(session, files, owner).get(theirs.document.id)
    with pytest.raises(DocumentNotFound):
        await service(session, files, owner).load_pdf(theirs.document.id)
    assert (await service(session, files, owner).list_documents()).items == ()


async def test_reports_an_unknown_document(session: AsyncSession, files: MemoryFileStore, owner: User) -> None:
    with pytest.raises(DocumentNotFound):
        await service(session, files, owner).get(uuid.uuid4())


async def test_gives_back_the_original_pdf(session: AsyncSession, files: MemoryFileStore, owner: User) -> None:
    submission = await service(session, files, owner).submit("inv-1042.pdf", PDF)

    stored = await service(session, files, owner).load_pdf(submission.document.id)

    assert (stored.filename, stored.content) == ("inv-1042.pdf", PDF)


async def test_lists_the_owners_documents_of_every_status(
    session: AsyncSession, files: MemoryFileStore, owner: User
) -> None:
    documents = service(session, files, owner)
    await upload_many(documents, 2)

    page = await documents.list_documents()

    assert sorted(item.filename for item in page.items) == ["0.pdf", "1.pdf"]
    assert all(item.status is DocumentStatus.QUEUED and item.invoice is None for item in page.items)


async def test_a_guest_can_upload_a_fixed_number_of_documents(session: AsyncSession, files: MemoryFileStore) -> None:
    documents = service(session, files, await add_user(session, UserKind.GUEST))
    await upload_many(documents, 2)

    with pytest.raises(UploadLimitReached, match="guests can upload 2 documents"):
        await documents.submit("one-more.pdf", pdf(99))
    assert (await documents.allowance()).used == 2


async def test_uploading_a_known_file_again_does_not_use_the_allowance(
    session: AsyncSession, files: MemoryFileStore
) -> None:
    documents = service(session, files, await add_user(session, UserKind.GUEST))
    await upload_many(documents, 2)

    again = await documents.submit("0-again.pdf", pdf(0))

    assert not again.created


async def test_a_member_gets_a_fresh_allowance_after_a_day(
    session: AsyncSession, files: MemoryFileStore, owner: User
) -> None:
    documents = service(session, files, owner)
    await upload_many(documents, 3)
    with pytest.raises(UploadLimitReached, match="last 24 hours"):
        await documents.submit("one-more.pdf", pdf(99))

    await session.execute(
        update(DocumentRow)
        .where(DocumentRow.owner_id == owner.id)
        .values(created_at=datetime.now(UTC) - timedelta(days=2))
    )

    assert (await documents.submit("one-more.pdf", pdf(99))).created


async def test_stops_everyone_when_the_demo_reaches_its_daily_cap(
    session: AsyncSession, files: MemoryFileStore, owner: User
) -> None:
    await upload_many(service(session, files, owner), 3)
    await upload_many(service(session, files, await add_user(session)), 2, start=10)

    with pytest.raises(DemoLimitReached):
        await service(session, files, await add_user(session)).submit("late.pdf", pdf(50))


async def test_system_accounts_have_no_limits(session: AsyncSession, files: MemoryFileStore) -> None:
    documents = service(session, files, await add_user(session, UserKind.SYSTEM))

    await upload_many(documents, 7)

    assert (await documents.allowance()).limit is None


async def test_two_simultaneous_uploads_of_one_file_create_one_document(
    committed_sessions: async_sessionmaker[AsyncSession], files: MemoryFileStore
) -> None:
    async with committed_sessions.begin() as setup:
        owner = await add_user(setup)

    async def upload() -> tuple[bool, uuid.UUID]:
        async with committed_sessions() as session:
            submission = await service(session, files, owner).submit("inv-1042.pdf", PDF)
            return submission.created, submission.document.id

    results = await asyncio.gather(upload(), upload())

    assert sorted(created for created, _ in results) == [False, True]
    assert results[0][1] == results[1][1]
