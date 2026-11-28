import uuid
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from invoice_agent.extraction.pipeline import PipelineResult
from invoice_agent.invoices.records import DocumentRecord
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_agent.storage.mappers import document_from_row, invoice_to_row, issue_to_row
from invoice_agent.storage.tables import DocumentRow, InvoiceRow

WITH_RESULT = (
    selectinload(DocumentRow.issues),
    selectinload(DocumentRow.invoice).selectinload(InvoiceRow.line_items),
)


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, *, filename: str, sha256: str, size_bytes: int, storage_key: str) -> DocumentRecord:
        row = DocumentRow(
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

    async def get_by_sha256(self, sha256: str) -> DocumentRecord | None:
        row = await self._load(DocumentRow.sha256 == sha256)
        return document_from_row(row) if row is not None else None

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
