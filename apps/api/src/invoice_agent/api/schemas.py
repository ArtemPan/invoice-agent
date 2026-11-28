import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Self

from pydantic import BaseModel

from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Currency, Invoice
from invoice_agent.invoices.records import DocumentRecord, InvoiceSummary
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_agent.storage.pagination import Page


class TokenUsageOut(BaseModel):
    input_tokens: int
    output_tokens: int


class DocumentOut(BaseModel):
    id: uuid.UUID
    filename: str
    status: DocumentStatus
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
            attempts=record.attempts,
            created_at=record.created_at,
            processed_at=record.processed_at,
            error=record.error,
            model_version=record.model_version,
            usage=TokenUsageOut(input_tokens=record.input_tokens, output_tokens=record.output_tokens),
            issues=list(record.issues),
            invoice=record.invoice,
        )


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
