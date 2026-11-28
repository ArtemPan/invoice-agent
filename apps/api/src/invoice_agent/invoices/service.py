import uuid
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.invoices.errors import DocumentNotFound, FileTooLarge, NotAPdf
from invoice_agent.invoices.records import DocumentRecord, InvoiceSummary
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_agent.llm.document import Document
from invoice_agent.storage.documents import DocumentRepository
from invoice_agent.storage.files import FileStore
from invoice_agent.storage.invoices import InvoiceRepository
from invoice_agent.storage.pagination import Cursor, Page

PDF_SIGNATURE = b"%PDF-"


@dataclass(frozen=True)
class Submission:
    document: DocumentRecord
    created: bool


class DocumentService:
    def __init__(self, session: AsyncSession, files: FileStore, *, max_upload_bytes: int) -> None:
        self._session = session
        self._files = files
        self._max_upload_bytes = max_upload_bytes
        self._documents = DocumentRepository(session)
        self._invoices = InvoiceRepository(session)

    async def submit(self, filename: str, content: bytes) -> Submission:
        if len(content) > self._max_upload_bytes:
            raise FileTooLarge(len(content), self._max_upload_bytes)
        if not content.startswith(PDF_SIGNATURE):
            raise NotAPdf(filename)

        document = Document(filename=filename, content=content)
        existing = await self._documents.get_by_sha256(document.sha256)
        if existing is not None:
            return Submission(existing, created=False)

        storage_key = f"{document.sha256}.pdf"
        await self._files.save(storage_key, content)
        try:
            record = await self._documents.add(
                filename=filename, sha256=document.sha256, size_bytes=len(content), storage_key=storage_key
            )
            await self._session.commit()
        except IntegrityError:
            await self._session.rollback()
            return Submission(await self._require_by_sha256(document.sha256), created=False)
        return Submission(record, created=True)

    async def get(self, document_id: uuid.UUID) -> DocumentRecord:
        record = await self._documents.get(document_id)
        if record is None:
            raise DocumentNotFound(document_id)
        return record

    async def list_invoices(
        self,
        *,
        status: DocumentStatus | None = None,
        supplier: str | None = None,
        limit: int = 50,
        cursor: Cursor | None = None,
    ) -> Page[InvoiceSummary]:
        return await self._invoices.list(status=status, supplier=supplier, limit=limit, cursor=cursor)

    async def _require_by_sha256(self, sha256: str) -> DocumentRecord:
        record = await self._documents.get_by_sha256(sha256)
        if record is None:
            raise LookupError(f"document with sha256 {sha256} disappeared during upload")
        return record
