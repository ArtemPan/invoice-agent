import asyncio
import uuid
from collections.abc import Callable
from dataclasses import replace
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.extraction.pipeline import ExtractionPipeline, PipelineResult
from invoice_agent.invoices.errors import DocumentNotFound
from invoice_agent.invoices.history import history_issues
from invoice_agent.invoices.records import DocumentRecord
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_agent.llm.document import Document
from invoice_agent.storage.documents import DocumentRepository
from invoice_agent.storage.files import FileStore

PENDING = (DocumentStatus.QUEUED, DocumentStatus.PROCESSING)


class DocumentProcessor:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        files: FileStore,
        pipeline: ExtractionPipeline,
        today: Callable[[], date] = date.today,
        poll_interval: float = 1.0,
    ) -> None:
        self._sessions = sessions
        self._files = files
        self._pipeline = pipeline
        self._today = today
        self._poll_interval = poll_interval

    async def process_next(self) -> DocumentRecord | None:
        async with self._sessions.begin() as session:
            claimed = await DocumentRepository(session).claim_next_queued()
        if claimed is None:
            return None
        return await self._process(claimed)

    async def process(self, document_id: uuid.UUID) -> DocumentRecord:
        claimed = await self._claim(document_id)
        while claimed is None:
            await asyncio.sleep(self._poll_interval)
            record = await self._get(document_id)
            if record.status not in PENDING:
                return record
            claimed = await self._claim(document_id, queued_only=True)
        return await self._process(claimed)

    async def requeue_stuck(self) -> int:
        async with self._sessions.begin() as session:
            return await DocumentRepository(session).requeue_stuck()

    async def _claim(self, document_id: uuid.UUID, *, queued_only: bool = False) -> DocumentRecord | None:
        async with self._sessions.begin() as session:
            documents = DocumentRepository(session)
            if await documents.get(document_id) is None:
                raise DocumentNotFound(document_id)
            return await documents.claim(document_id, queued_only=queued_only)

    async def _get(self, document_id: uuid.UUID) -> DocumentRecord:
        async with self._sessions() as session:
            record = await DocumentRepository(session).get(document_id)
        if record is None:
            raise DocumentNotFound(document_id)
        return record

    async def _process(self, record: DocumentRecord) -> DocumentRecord:
        try:
            content = await self._files.load(record.storage_key)
        except FileNotFoundError:
            async with self._sessions.begin() as session:
                return await DocumentRepository(session).mark_failed(record.id, "the stored file is missing")

        result = await self._pipeline.run(Document(filename=record.filename, content=content), self._today())
        async with self._sessions.begin() as session:
            documents = DocumentRepository(session)
            result = await self._with_history(documents, record, result)
            return await documents.save_result(record.id, result)

    async def _with_history(
        self, documents: DocumentRepository, record: DocumentRecord, result: PipelineResult
    ) -> PipelineResult:
        if result.invoice is None:
            return result
        others = [other for other in await documents.list_with_invoices(record.owner_id) if other.id != record.id]
        found = history_issues(result.invoice, others)
        if not found:
            return result
        return replace(result, issues=(*result.issues, *found), status=DocumentStatus.NEEDS_REVIEW)
