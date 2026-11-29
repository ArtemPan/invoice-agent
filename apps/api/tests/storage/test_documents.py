import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.accounts.users import CLI_USER_ID, User
from invoice_agent.extraction.pipeline import PipelineResult
from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.statuses import DocumentKind, DocumentOrigin, DocumentStatus
from invoice_agent.llm.reader import TokenUsage
from invoice_agent.storage.documents import DocumentRepository
from invoice_agent.storage.tables import DocumentRow
from tests.factories import add_user, invoice_payload, make_invoice

TOTAL_MISMATCH = Issue.error("total_mismatch", "total", "subtotal plus tax is 1440.00, the invoice says 1400.00")
FUTURE_DATE = Issue.warning("issue_date_in_future", "issue_date", "issue date is after today")


async def add_document(
    documents: DocumentRepository, name: str = "inv-1042", owner_id: uuid.UUID = CLI_USER_ID
) -> uuid.UUID:
    record = await documents.add(
        owner_id=owner_id,
        filename=f"{name}.pdf",
        sha256=name.ljust(64, "0"),
        size_bytes=48_000,
        storage_key=f"{name}.pdf",
    )
    return record.id


def pipeline_result(
    status: DocumentStatus,
    *,
    invoice: Invoice | None = None,
    payload: ReadPayload | None = None,
    issues: tuple[Issue, ...] = (),
    error: str | None = None,
) -> PipelineResult:
    return PipelineResult(
        status=status,
        attempts=1,
        usage=TokenUsage(1800, 500),
        issues=issues,
        invoice=invoice,
        payload=payload,
        model_version="gemini-3.5-flash-lite",
        error=error,
    )


async def test_new_documents_wait_in_the_queue(session: AsyncSession) -> None:
    documents = DocumentRepository(session)

    document_id = await add_document(documents)
    stored = await documents.get(document_id)

    assert stored is not None
    assert stored.status is DocumentStatus.QUEUED
    assert await documents.get_by_sha256(CLI_USER_ID, stored.sha256) == stored
    assert await documents.get_owned(CLI_USER_ID, document_id) == stored
    assert await documents.get(uuid.uuid4()) is None


async def test_finds_a_document_only_for_its_owner(session: AsyncSession, owner: User) -> None:
    documents = DocumentRepository(session)
    document_id = await add_document(documents, owner_id=owner.id)
    stored = await documents.get(document_id)
    assert stored is not None

    assert await documents.get_owned(CLI_USER_ID, document_id) is None
    assert await documents.get_by_sha256(CLI_USER_ID, stored.sha256) is None


async def test_saves_an_extracted_invoice_with_its_lines_and_model_output(session: AsyncSession) -> None:
    documents = DocumentRepository(session)
    document_id = await add_document(documents)

    saved = await documents.save_result(
        document_id,
        pipeline_result(DocumentStatus.VALID, invoice=make_invoice(), payload=invoice_payload()),
    )

    assert saved.status is DocumentStatus.VALID
    assert saved.invoice == make_invoice()
    assert saved.raw_output == invoice_payload().model_dump(mode="json")
    assert (saved.input_tokens, saved.output_tokens) == (1800, 500)
    assert saved.processed_at is not None


async def test_keeps_issues_in_the_order_the_rules_found_them(session: AsyncSession) -> None:
    documents = DocumentRepository(session)
    document_id = await add_document(documents)

    saved = await documents.save_result(
        document_id, pipeline_result(DocumentStatus.NEEDS_REVIEW, issues=(TOTAL_MISMATCH, FUTURE_DATE))
    )

    assert saved.issues == (TOTAL_MISMATCH, FUTURE_DATE)
    assert saved.invoice is None


async def test_processing_again_replaces_the_previous_result(session: AsyncSession) -> None:
    documents = DocumentRepository(session)
    document_id = await add_document(documents)
    await documents.save_result(document_id, pipeline_result(DocumentStatus.NEEDS_REVIEW, issues=(TOTAL_MISMATCH,)))

    saved = await documents.save_result(
        document_id, pipeline_result(DocumentStatus.REJECTED, payload=ReadPayload(kind=DocumentKind.OTHER))
    )

    assert saved.status is DocumentStatus.REJECTED
    assert saved.issues == ()
    assert saved.attempts == 2
    assert (saved.input_tokens, saved.output_tokens) == (3600, 1000)


async def test_marks_a_document_failed_with_the_reason(session: AsyncSession) -> None:
    documents = DocumentRepository(session)
    document_id = await add_document(documents)

    failed = await documents.mark_failed(document_id, "file is missing from storage")

    assert (failed.status, failed.error) == (DocumentStatus.FAILED, "file is missing from storage")


async def test_claims_the_oldest_queued_document(session: AsyncSession) -> None:
    documents = DocumentRepository(session)
    newer = await add_document(documents, "newer")
    older = await add_document(documents, "older")
    await session.execute(
        update(DocumentRow).where(DocumentRow.id == older).values(created_at=datetime.now(UTC) - timedelta(minutes=5))
    )

    claimed = await documents.claim_next_queued()

    assert claimed is not None
    assert (claimed.id, claimed.status) == (older, DocumentStatus.PROCESSING)
    second = await documents.claim_next_queued()
    assert second is not None and second.id == newer
    assert await documents.claim_next_queued() is None


async def test_two_workers_never_claim_the_same_document(
    committed_sessions: async_sessionmaker[AsyncSession],
) -> None:
    async with committed_sessions.begin() as setup:
        await add_document(DocumentRepository(setup), "first")
        await add_document(DocumentRepository(setup), "second")

    async with committed_sessions() as worker_a, committed_sessions() as worker_b, worker_a.begin(), worker_b.begin():
        claimed_by_a = await DocumentRepository(worker_a).claim_next_queued()
        claimed_by_b = await asyncio.wait_for(DocumentRepository(worker_b).claim_next_queued(), timeout=5)

    assert claimed_by_a is not None and claimed_by_b is not None
    assert claimed_by_a.id != claimed_by_b.id


async def test_puts_documents_left_in_processing_back_in_the_queue(session: AsyncSession) -> None:
    documents = DocumentRepository(session)
    await add_document(documents)
    await documents.claim_next_queued()

    assert await documents.requeue_stuck() == 1
    claimed = await documents.claim_next_queued()
    assert claimed is not None


async def test_lists_documents_with_their_invoice_and_issue_count(session: AsyncSession, owner: User) -> None:
    documents = DocumentRepository(session)
    queued = await add_document(documents, "queued", owner.id)
    reviewed = await add_document(documents, "reviewed", owner.id)
    await documents.save_result(
        reviewed,
        pipeline_result(DocumentStatus.NEEDS_REVIEW, invoice=make_invoice(), issues=(TOTAL_MISMATCH, FUTURE_DATE)),
    )
    await add_document(documents, "someone-elses")

    page = await documents.list(owner.id)

    by_id = {item.id: item for item in page.items}
    assert set(by_id) == {queued, reviewed}
    assert (by_id[queued].invoice, by_id[queued].issue_count) == (None, 0)
    headline = by_id[reviewed].invoice
    assert headline is not None
    assert (headline.invoice_number, headline.total, by_id[reviewed].issue_count) == (
        "INV-1042",
        make_invoice().total,
        2,
    )


async def test_lists_only_documents_with_the_requested_status(session: AsyncSession, owner: User) -> None:
    documents = DocumentRepository(session)
    await add_document(documents, "queued", owner.id)
    failed = await add_document(documents, "failed", owner.id)
    await documents.mark_failed(failed, "broken file")

    page = await documents.list(owner.id, status=DocumentStatus.FAILED)

    assert [item.id for item in page.items] == [failed]


async def test_counts_uploads_per_owner_and_period(session: AsyncSession, owner: User) -> None:
    documents = DocumentRepository(session)
    old = await add_document(documents, "old", owner.id)
    await add_document(documents, "new", owner.id)
    await add_document(documents, "elsewhere")
    await session.execute(
        update(DocumentRow).where(DocumentRow.id == old).values(created_at=datetime.now(UTC) - timedelta(days=2))
    )
    yesterday = datetime.now(UTC) - timedelta(days=1)

    assert await documents.count_uploads(owner_id=owner.id) == 2
    assert await documents.count_uploads(owner_id=owner.id, since=yesterday) == 1
    assert await documents.count_uploads(since=yesterday) >= 2


async def test_copies_finished_documents_as_samples(session: AsyncSession, owner: User) -> None:
    documents = DocumentRepository(session)
    source = await add_user(session)
    finished = await add_document(documents, "finished", source.id)
    await documents.save_result(
        finished, pipeline_result(DocumentStatus.NEEDS_REVIEW, invoice=make_invoice(), issues=(TOTAL_MISMATCH,))
    )
    await add_document(documents, "still-queued", source.id)

    copied = await documents.copy_samples(source.id, owner.id)

    page = await documents.list(owner.id)
    assert copied == 1
    [summary] = page.items
    copy = await documents.get_owned(owner.id, summary.id)
    original = await documents.get(finished)
    assert copy is not None and original is not None
    assert copy.origin is DocumentOrigin.SAMPLE
    assert (copy.invoice, copy.issues, copy.storage_key) == (original.invoice, original.issues, original.storage_key)
    assert await documents.count_uploads(owner_id=owner.id) == 0


async def test_claims_a_named_document_unless_someone_is_processing_it(session: AsyncSession) -> None:
    documents = DocumentRepository(session)
    document_id = await add_document(documents)
    await documents.mark_failed(document_id, "first try failed")

    claimed = await documents.claim(document_id)

    assert claimed is not None and claimed.status is DocumentStatus.PROCESSING
    assert await documents.claim(document_id) is None


async def test_keeps_the_discount_and_the_totals_rate(session: AsyncSession) -> None:
    documents = DocumentRepository(session)
    document_id = await add_document(documents)
    invoice = make_invoice(
        discount=Decimal("120.00"), tax_rate=Decimal("20"), tax_total=Decimal("216.00"), total=Decimal("1296.00")
    )

    saved = await documents.save_result(document_id, pipeline_result(DocumentStatus.VALID, invoice=invoice))

    assert saved.invoice == invoice


async def test_claims_only_a_queued_document_when_asked(session: AsyncSession) -> None:
    documents = DocumentRepository(session)
    document_id = await add_document(documents)
    await documents.mark_failed(document_id, "finished elsewhere")

    assert await documents.claim(document_id, queued_only=True) is None
