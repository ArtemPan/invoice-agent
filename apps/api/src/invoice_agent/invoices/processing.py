import uuid
from collections.abc import Callable
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.extraction.pipeline import ExtractionPipeline
from invoice_agent.invoices.errors import DocumentNotFound
from invoice_agent.invoices.records import DocumentRecord
from invoice_agent.llm.document import Document
from invoice_agent.storage.documents import DocumentRepository
from invoice_agent.storage.files import FileStore


class DocumentProcessor:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        files: FileStore,
        pipeline: ExtractionPipeline,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._sessions = sessions
        self._files = files
        self._pipeline = pipeline
        self._today = today

    async def process_next(self) -> DocumentRecord | None:
        async with self._sessions.begin() as session:
            claimed = await DocumentRepository(session).claim_next_queued()
        if claimed is None:
            return None
        return await self._process(claimed)

    async def process(self, document_id: uuid.UUID) -> DocumentRecord:
        async with self._sessions() as session:
            record = await DocumentRepository(session).get(document_id)
        if record is None:
            raise DocumentNotFound(document_id)
        return await self._process(record)

    async def requeue_stuck(self) -> int:
        async with self._sessions.begin() as session:
            return await DocumentRepository(session).requeue_stuck()

    async def _process(self, record: DocumentRecord) -> DocumentRecord:
        try:
            content = await self._files.load(record.storage_key)
        except FileNotFoundError:
            async with self._sessions.begin() as session:
                return await DocumentRepository(session).mark_failed(record.id, "the stored file is missing")

        result = await self._pipeline.run(Document(filename=record.filename, content=content), self._today())
        async with self._sessions.begin() as session:
            return await DocumentRepository(session).save_result(record.id, result)
