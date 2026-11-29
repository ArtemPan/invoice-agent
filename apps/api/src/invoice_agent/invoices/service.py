import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.accounts.users import User
from invoice_agent.clock import utc_now
from invoice_agent.invoices.errors import (
    DocumentNotApprovable,
    DocumentNotEditable,
    DocumentNotFound,
    FileTooLarge,
    NotAPdf,
)
from invoice_agent.invoices.export import to_csv
from invoice_agent.invoices.history import PriceChange, history_issues, price_changes
from invoice_agent.invoices.issues import Severity
from invoice_agent.invoices.limits import Allowance, UploadLimits, UploadPolicy
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.records import DocumentRecord, DocumentSummary, InvoiceSummary
from invoice_agent.invoices.rules import validate
from invoice_agent.invoices.statuses import DocumentOrigin, DocumentStatus
from invoice_agent.llm.document import Document
from invoice_agent.storage.documents import DocumentRepository
from invoice_agent.storage.files import FileStore
from invoice_agent.storage.invoices import InvoiceRepository
from invoice_agent.storage.pagination import Cursor, Page

PDF_SIGNATURE = b"%PDF-"
EDITABLE = (DocumentStatus.VALID, DocumentStatus.NEEDS_REVIEW, DocumentStatus.APPROVED)


@dataclass(frozen=True)
class Submission:
    document: DocumentRecord
    created: bool


@dataclass(frozen=True)
class StoredPdf:
    filename: str
    content: bytes


class DocumentService:
    def __init__(
        self,
        session: AsyncSession,
        files: FileStore,
        owner: User,
        *,
        max_upload_bytes: int,
        limits: UploadLimits | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._session = session
        self._files = files
        self._owner = owner
        self._max_upload_bytes = max_upload_bytes
        self._documents = DocumentRepository(session)
        self._invoices = InvoiceRepository(session)
        self._clock = clock
        self._policy = UploadPolicy(self._documents, limits or UploadLimits(), clock)

    async def submit(self, filename: str, content: bytes, origin: DocumentOrigin = DocumentOrigin.UPLOAD) -> Submission:
        if len(content) > self._max_upload_bytes:
            raise FileTooLarge(len(content), self._max_upload_bytes)
        if not content.startswith(PDF_SIGNATURE):
            raise NotAPdf(filename)

        document = Document(filename=filename, content=content)
        existing = await self._documents.get_by_sha256(self._owner.id, document.sha256)
        if existing is not None:
            return Submission(existing, created=False)
        await self._policy.check(self._owner)

        storage_key = f"{document.sha256}.pdf"
        await self._files.save(storage_key, content)
        try:
            record = await self._documents.add(
                owner_id=self._owner.id,
                filename=filename,
                sha256=document.sha256,
                size_bytes=len(content),
                storage_key=storage_key,
                origin=origin,
            )
            await self._session.commit()
        except IntegrityError:
            await self._session.rollback()
            return Submission(await self._require_by_sha256(document.sha256), created=False)
        return Submission(record, created=True)

    async def get(self, document_id: uuid.UUID) -> DocumentRecord:
        record = await self._documents.get_owned(self._owner.id, document_id)
        if record is None:
            raise DocumentNotFound(document_id)
        return record

    async def load_pdf(self, document_id: uuid.UUID) -> StoredPdf:
        record = await self.get(document_id)
        try:
            content = await self._files.load(record.storage_key)
        except FileNotFoundError as error:
            raise DocumentNotFound(document_id) from error
        return StoredPdf(record.filename, content)

    async def list_documents(
        self, *, status: DocumentStatus | None = None, limit: int = 50, cursor: Cursor | None = None
    ) -> Page[DocumentSummary]:
        return await self._documents.list(self._owner.id, status=status, limit=limit, cursor=cursor)

    async def list_invoices(
        self,
        *,
        status: DocumentStatus | None = None,
        supplier: str | None = None,
        limit: int = 50,
        cursor: Cursor | None = None,
    ) -> Page[InvoiceSummary]:
        return await self._invoices.list(self._owner.id, status=status, supplier=supplier, limit=limit, cursor=cursor)

    async def correct(self, document_id: uuid.UUID, invoice: Invoice) -> DocumentRecord:
        record = await self.get(document_id)
        if record.invoice is None or record.status not in EDITABLE:
            raise DocumentNotEditable(document_id)
        now = self._clock()
        others = [other for other in await self._documents.list_with_invoices(self._owner.id) if other.id != record.id]
        issues = validate(invoice, now.date()) + history_issues(invoice, others)
        corrected = await self._documents.save_correction(record.id, invoice, issues, now)
        await self._session.commit()
        return corrected

    async def approve(self, document_id: uuid.UUID) -> DocumentRecord:
        record = await self.get(document_id)
        if record.status is DocumentStatus.APPROVED:
            return record
        has_errors = any(issue.severity is Severity.ERROR for issue in record.issues)
        if record.status not in (DocumentStatus.VALID, DocumentStatus.NEEDS_REVIEW) or has_errors:
            raise DocumentNotApprovable(document_id)
        approved = await self._documents.approve(record.id, self._clock())
        await self._session.commit()
        return approved

    async def delete(self, document_id: uuid.UUID) -> None:
        record = await self.get(document_id)
        await self._documents.delete(record.id)
        await self._session.commit()

    async def price_changes(self) -> list[PriceChange]:
        return price_changes(await self._documents.list_with_invoices(self._owner.id))

    async def export_csv(self, status: DocumentStatus | None = None) -> str:
        return to_csv(await self._documents.list_with_invoices(self._owner.id, status))

    async def allowance(self) -> Allowance:
        return await self._policy.allowance(self._owner)

    async def _require_by_sha256(self, sha256: str) -> DocumentRecord:
        record = await self._documents.get_by_sha256(self._owner.id, sha256)
        if record is None:
            raise LookupError(f"document with sha256 {sha256} disappeared during upload")
        return record
