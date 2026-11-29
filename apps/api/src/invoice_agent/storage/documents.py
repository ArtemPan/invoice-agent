import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, delete, func, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from invoice_agent.extraction.pipeline import PipelineResult
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.records import DocumentRecord, DocumentSummary
from invoice_agent.invoices.statuses import COUNTED_ORIGINS, DocumentOrigin, DocumentStatus
from invoice_agent.storage.mappers import document_from_row, invoice_to_row, issue_to_row, summary_from_document
from invoice_agent.storage.pagination import Cursor, Page, page_of
from invoice_agent.storage.tables import DocumentRow, InvoiceRow, IssueRow

WITH_RESULT = (
    selectinload(DocumentRow.issues),
    selectinload(DocumentRow.invoice).selectinload(InvoiceRow.line_items),
)
FINISHED = (
    DocumentStatus.VALID,
    DocumentStatus.NEEDS_REVIEW,
    DocumentStatus.APPROVED,
    DocumentStatus.REJECTED,
    DocumentStatus.FAILED,
)


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self,
        *,
        owner_id: uuid.UUID,
        filename: str,
        sha256: str,
        size_bytes: int,
        storage_key: str,
        origin: DocumentOrigin = DocumentOrigin.UPLOAD,
    ) -> DocumentRecord:
        row = DocumentRow(
            owner_id=owner_id,
            origin=origin,
            filename=filename,
            sha256=sha256,
            size_bytes=size_bytes,
            storage_key=storage_key,
            status=DocumentStatus.QUEUED,
        )
        self._session.add(row)
        await self._session.flush()
        return await self._require(row.id)

    async def get(self, document_id: uuid.UUID) -> DocumentRecord | None:
        row = await self._load(DocumentRow.id == document_id)
        return document_from_row(row) if row is not None else None

    async def get_owned(self, owner_id: uuid.UUID, document_id: uuid.UUID) -> DocumentRecord | None:
        row = await self._load((DocumentRow.id == document_id) & (DocumentRow.owner_id == owner_id))
        return document_from_row(row) if row is not None else None

    async def get_by_sha256(self, owner_id: uuid.UUID, sha256: str) -> DocumentRecord | None:
        row = await self._load((DocumentRow.sha256 == sha256) & (DocumentRow.owner_id == owner_id))
        return document_from_row(row) if row is not None else None

    async def list(
        self,
        owner_id: uuid.UUID,
        *,
        status: DocumentStatus | None = None,
        limit: int = 50,
        cursor: Cursor | None = None,
    ) -> Page[DocumentSummary]:
        issue_count = (
            select(func.count()).where(IssueRow.document_id == DocumentRow.id).correlate(DocumentRow).scalar_subquery()
        )
        query = (
            select(DocumentRow, InvoiceRow, issue_count)
            .outerjoin(InvoiceRow, InvoiceRow.document_id == DocumentRow.id)
            .where(DocumentRow.owner_id == owner_id)
            .order_by(DocumentRow.created_at.desc(), DocumentRow.id.desc())
            .limit(limit + 1)
        )
        if status is not None:
            query = query.where(DocumentRow.status == status)
        if cursor is not None:
            query = query.where(
                tuple_(DocumentRow.created_at, DocumentRow.id) < (cursor.created_at, cursor.document_id)
            )

        rows = (await self._session.execute(query)).all()
        summaries = [summary_from_document(document, invoice, count) for document, invoice, count in rows]
        return page_of(summaries, limit, lambda summary: Cursor(summary.created_at, summary.id))

    async def count_uploads(self, *, owner_id: uuid.UUID | None = None, since: datetime | None = None) -> int:
        query = select(func.count()).select_from(DocumentRow).where(DocumentRow.origin.in_(COUNTED_ORIGINS))
        if owner_id is not None:
            query = query.where(DocumentRow.owner_id == owner_id)
        if since is not None:
            query = query.where(DocumentRow.created_at > since)
        return await self._session.scalar(query) or 0

    async def copy_samples(self, source_owner_id: uuid.UUID, target_owner_id: uuid.UUID) -> int:
        rows = await self._session.scalars(
            select(DocumentRow)
            .where(DocumentRow.owner_id == source_owner_id, DocumentRow.status.in_(FINISHED))
            .order_by(DocumentRow.created_at, DocumentRow.id)
            .options(*WITH_RESULT)
        )
        copies = [sample_copy(document_from_row(row), target_owner_id) for row in rows]
        self._session.add_all(copies)
        await self._session.flush()
        return len(copies)

    async def delete(self, document_id: uuid.UUID) -> None:
        await self._session.execute(delete(DocumentRow).where(DocumentRow.id == document_id))

    async def delete_owned(self, owner_id: uuid.UUID) -> int:
        result = await self._session.execute(
            delete(DocumentRow).where(DocumentRow.owner_id == owner_id).returning(DocumentRow.id)
        )
        return len(result.all())

    async def claim_next_queued(self) -> DocumentRecord | None:
        query = (
            select(DocumentRow.id)
            .where(DocumentRow.status == DocumentStatus.QUEUED)
            .order_by(DocumentRow.created_at, DocumentRow.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        document_id = await self._session.scalar(query)
        if document_id is None:
            return None
        await self._session.execute(
            update(DocumentRow).where(DocumentRow.id == document_id).values(status=DocumentStatus.PROCESSING)
        )
        return await self._require(document_id)

    async def claim(self, document_id: uuid.UUID, *, queued_only: bool = False) -> DocumentRecord | None:
        claimable = (
            DocumentRow.status == DocumentStatus.QUEUED
            if queued_only
            else DocumentRow.status != DocumentStatus.PROCESSING
        )
        query = select(DocumentRow.id).where(DocumentRow.id == document_id, claimable).with_for_update(skip_locked=True)
        if await self._session.scalar(query) is None:
            return None
        await self._session.execute(
            update(DocumentRow).where(DocumentRow.id == document_id).values(status=DocumentStatus.PROCESSING)
        )
        return await self._require(document_id)

    async def requeue_stuck(self) -> int:
        result = await self._session.execute(
            update(DocumentRow)
            .where(DocumentRow.status == DocumentStatus.PROCESSING)
            .values(status=DocumentStatus.QUEUED)
            .returning(DocumentRow.id)
        )
        return len(result.all())

    async def save_result(self, document_id: uuid.UUID, result: PipelineResult) -> DocumentRecord:
        row = await self._load_for_update(document_id)
        row.status = result.status
        row.attempts += result.attempts
        row.error = result.error
        row.model_version = result.model_version
        row.input_tokens += result.usage.input_tokens
        row.output_tokens += result.usage.output_tokens
        row.raw_output = result.payload.model_dump(mode="json") if result.payload is not None else None
        row.processed_at = datetime.now(UTC)
        row.issues = [issue_to_row(issue, position) for position, issue in enumerate(result.issues)]
        row.invoice = invoice_to_row(result.invoice) if result.invoice is not None else None
        await self._session.flush()
        return await self._require(document_id)

    async def save_correction(
        self, document_id: uuid.UUID, invoice: Invoice, issues: Sequence[Issue], at: datetime
    ) -> DocumentRecord:
        row = await self._load_for_update(document_id)
        row.invoice = None
        await self._session.flush()
        row.invoice = invoice_to_row(invoice)
        row.issues = [issue_to_row(issue, position) for position, issue in enumerate(issues)]
        row.status = DocumentStatus.NEEDS_REVIEW if issues else DocumentStatus.VALID
        row.corrected_at = at
        row.approved_at = None
        await self._session.flush()
        return await self._require(document_id)

    async def approve(self, document_id: uuid.UUID, at: datetime) -> DocumentRecord:
        row = await self._load_for_update(document_id)
        row.status = DocumentStatus.APPROVED
        row.approved_at = at
        await self._session.flush()
        return await self._require(document_id)

    async def list_with_invoices(
        self, owner_id: uuid.UUID, status: DocumentStatus | None = None
    ) -> list[DocumentRecord]:
        query = (
            select(DocumentRow)
            .join(InvoiceRow, InvoiceRow.document_id == DocumentRow.id)
            .where(DocumentRow.owner_id == owner_id)
            .order_by(DocumentRow.created_at.desc(), DocumentRow.id.desc())
            .options(*WITH_RESULT)
        )
        if status is not None:
            query = query.where(DocumentRow.status == status)
        return [document_from_row(row) for row in await self._session.scalars(query)]

    async def mark_failed(self, document_id: uuid.UUID, error: str) -> DocumentRecord:
        row = await self._load_for_update(document_id)
        row.status = DocumentStatus.FAILED
        row.error = error
        row.processed_at = datetime.now(UTC)
        await self._session.flush()
        return await self._require(document_id)

    async def _load(self, condition: ColumnElement[bool]) -> DocumentRow | None:
        return await self._session.scalar(select(DocumentRow).where(condition).options(*WITH_RESULT))

    async def _load_for_update(self, document_id: uuid.UUID) -> DocumentRow:
        row = await self._load(DocumentRow.id == document_id)
        if row is None:
            raise LookupError(f"document {document_id} does not exist")
        return row

    async def _require(self, document_id: uuid.UUID) -> DocumentRecord:
        self._session.expire_all()
        return document_from_row(await self._load_for_update(document_id))


def sample_copy(record: DocumentRecord, owner_id: uuid.UUID) -> DocumentRow:
    return DocumentRow(
        owner_id=owner_id,
        origin=DocumentOrigin.SAMPLE,
        filename=record.filename,
        sha256=record.sha256,
        size_bytes=record.size_bytes,
        storage_key=record.storage_key,
        status=record.status,
        attempts=record.attempts,
        error=record.error,
        model_version=record.model_version,
        input_tokens=record.input_tokens,
        output_tokens=record.output_tokens,
        raw_output=record.raw_output,
        created_at=record.created_at,
        processed_at=record.processed_at,
        issues=[issue_to_row(issue, position) for position, issue in enumerate(record.issues)],
        invoice=invoice_to_row(record.invoice) if record.invoice is not None else None,
    )
