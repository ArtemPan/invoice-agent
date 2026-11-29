import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Currency, Invoice
from invoice_agent.invoices.statuses import DocumentOrigin, DocumentStatus


@dataclass(frozen=True)
class DocumentRecord:
    id: uuid.UUID
    owner_id: uuid.UUID
    filename: str
    sha256: str
    size_bytes: int
    storage_key: str
    status: DocumentStatus
    origin: DocumentOrigin
    attempts: int
    created_at: datetime
    processed_at: datetime | None = None
    corrected_at: datetime | None = None
    approved_at: datetime | None = None
    error: str | None = None
    model_version: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    raw_output: dict[str, Any] | None = None
    issues: tuple[Issue, ...] = ()
    invoice: Invoice | None = None


@dataclass(frozen=True)
class InvoiceSummary:
    document_id: uuid.UUID
    status: DocumentStatus
    invoice_number: str
    supplier_name: str
    issue_date: date
    currency: Currency
    total: Decimal
    created_at: datetime


@dataclass(frozen=True)
class InvoiceHeadline:
    invoice_number: str
    supplier_name: str
    currency: Currency
    total: Decimal


@dataclass(frozen=True)
class DocumentSummary:
    id: uuid.UUID
    filename: str
    status: DocumentStatus
    origin: DocumentOrigin
    created_at: datetime
    processed_at: datetime | None
    issue_count: int
    invoice: InvoiceHeadline | None
