import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, EmailStr, Field

from invoice_agent.accounts.users import User, UserKind
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.limits import Allowance
from invoice_agent.invoices.models import Currency, Invoice
from invoice_agent.invoices.records import DocumentRecord, DocumentSummary, InvoiceHeadline, InvoiceSummary
from invoice_agent.invoices.statuses import DocumentOrigin, DocumentStatus
from invoice_agent.storage.pagination import Page


class RegistrationIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class SignInIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: uuid.UUID
    kind: UserKind
    email: str | None
    expires_at: datetime | None

    @classmethod
    def from_user(cls, user: User) -> Self:
        return cls(id=user.id, kind=user.kind, email=user.email, expires_at=user.expires_at)


class AllowanceOut(BaseModel):
    used: int
    limit: int | None

    @classmethod
    def from_allowance(cls, allowance: Allowance) -> Self:
        return cls(used=allowance.used, limit=allowance.limit)


class MeOut(BaseModel):
    user: UserOut
    uploads: AllowanceOut


class TokenUsageOut(BaseModel):
    input_tokens: int
    output_tokens: int


class DocumentOut(BaseModel):
    id: uuid.UUID
    filename: str
    status: DocumentStatus
    origin: DocumentOrigin
    attempts: int
    created_at: datetime
    processed_at: datetime | None
    error: str | None
    model_version: str | None
    usage: TokenUsageOut
    issues: list[Issue]
    invoice: Invoice | None

    @classmethod
    def from_record(cls, record: DocumentRecord) -> Self:
        return cls(
            id=record.id,
            filename=record.filename,
            status=record.status,
            origin=record.origin,
            attempts=record.attempts,
            created_at=record.created_at,
            processed_at=record.processed_at,
            error=record.error,
            model_version=record.model_version,
            usage=TokenUsageOut(input_tokens=record.input_tokens, output_tokens=record.output_tokens),
            issues=list(record.issues),
            invoice=record.invoice,
        )


class InvoiceHeadlineOut(BaseModel):
    invoice_number: str
    supplier_name: str
    currency: Currency
    total: Decimal

    @classmethod
    def from_headline(cls, headline: InvoiceHeadline) -> Self:
        return cls(
            invoice_number=headline.invoice_number,
            supplier_name=headline.supplier_name,
            currency=headline.currency,
            total=headline.total,
        )


class DocumentSummaryOut(BaseModel):
    id: uuid.UUID
    filename: str
    status: DocumentStatus
    origin: DocumentOrigin
    created_at: datetime
    processed_at: datetime | None
    issue_count: int
    invoice: InvoiceHeadlineOut | None

    @classmethod
    def from_summary(cls, summary: DocumentSummary) -> Self:
        return cls(
            id=summary.id,
            filename=summary.filename,
            status=summary.status,
            origin=summary.origin,
            created_at=summary.created_at,
            processed_at=summary.processed_at,
            issue_count=summary.issue_count,
            invoice=InvoiceHeadlineOut.from_headline(summary.invoice) if summary.invoice is not None else None,
        )


class DocumentListOut(BaseModel):
    items: list[DocumentSummaryOut]
    next_cursor: str | None

    @classmethod
    def from_page(cls, page: Page[DocumentSummary]) -> Self:
        return cls(items=[DocumentSummaryOut.from_summary(item) for item in page.items], next_cursor=page.next_cursor)


class InvoiceSummaryOut(BaseModel):
    document_id: uuid.UUID
    status: DocumentStatus
    invoice_number: str
    supplier_name: str
    issue_date: date
    currency: Currency
    total: Decimal

    @classmethod
    def from_summary(cls, summary: InvoiceSummary) -> Self:
        return cls(
            document_id=summary.document_id,
            status=summary.status,
            invoice_number=summary.invoice_number,
            supplier_name=summary.supplier_name,
            issue_date=summary.issue_date,
            currency=summary.currency,
            total=summary.total,
        )


class InvoiceListOut(BaseModel):
    items: list[InvoiceSummaryOut]
    next_cursor: str | None

    @classmethod
    def from_page(cls, page: Page[InvoiceSummary]) -> Self:
        return cls(items=[InvoiceSummaryOut.from_summary(item) for item in page.items], next_cursor=page.next_cursor)


class HealthOut(BaseModel):
    status: str
