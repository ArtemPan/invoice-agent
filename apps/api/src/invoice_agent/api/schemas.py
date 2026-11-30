import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Self

from pydantic import BaseModel, EmailStr, Field, model_validator

from invoice_agent.accounts.users import User, UserKind
from invoice_agent.chat.agent import Answer
from invoice_agent.chat.model import Message
from invoice_agent.invoices.history import PriceChange, PricePoint
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.limits import Allowance
from invoice_agent.invoices.models import Currency, Invoice
from invoice_agent.invoices.records import DocumentRecord, DocumentSummary, InvoiceHeadline, InvoiceSummary
from invoice_agent.invoices.statuses import DocumentOrigin, DocumentStatus
from invoice_agent.mail.inbox import InboxEntry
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


class PartyIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    address: str | None = Field(default=None, max_length=1000)
    tax_id: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=255)


class LineItemIn(BaseModel):
    description: str = Field(max_length=1000)
    quantity: Decimal = Field(max_digits=14, decimal_places=4)
    unit_price: Decimal = Field(max_digits=14, decimal_places=4)
    amount: Decimal = Field(max_digits=14, decimal_places=2)
    tax_rate: Decimal | None = Field(default=None, ge=0, le=100, decimal_places=2)


class InvoiceIn(BaseModel):
    invoice_number: str = Field(min_length=1, max_length=100)
    issue_date: date
    due_date: date | None = None
    currency: Currency
    purchase_order: str | None = Field(default=None, max_length=100)
    supplier: PartyIn
    customer: PartyIn
    line_items: list[LineItemIn] = Field(min_length=1, max_length=500)
    subtotal: Decimal = Field(max_digits=14, decimal_places=2)
    discount: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    tax_rate: Decimal | None = Field(default=None, ge=0, le=100, decimal_places=2)
    tax_total: Decimal = Field(max_digits=14, decimal_places=2)
    total: Decimal = Field(max_digits=14, decimal_places=2)

    def to_invoice(self) -> Invoice:
        return Invoice.model_validate(self.model_dump(), strict=False)


class DocumentOut(BaseModel):
    id: uuid.UUID
    filename: str
    status: DocumentStatus
    origin: DocumentOrigin
    attempts: int
    created_at: datetime
    processed_at: datetime | None
    corrected_at: datetime | None
    approved_at: datetime | None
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
            corrected_at=record.corrected_at,
            approved_at=record.approved_at,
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


class PricePointOut(BaseModel):
    document_id: uuid.UUID
    invoice_number: str
    issued: date
    unit_price: Decimal

    @classmethod
    def from_point(cls, point: PricePoint) -> Self:
        return cls(
            document_id=point.document_id,
            invoice_number=point.invoice_number,
            issued=point.issued,
            unit_price=point.unit_price,
        )


class PriceChangeOut(BaseModel):
    supplier: str
    description: str
    currency: Currency
    before: PricePointOut
    after: PricePointOut
    change_percent: Decimal

    @classmethod
    def from_change(cls, change: PriceChange) -> Self:
        return cls(
            supplier=change.supplier,
            description=change.description,
            currency=change.currency,
            before=PricePointOut.from_point(change.before),
            after=PricePointOut.from_point(change.after),
            change_percent=round(change.share * 100, 1),
        )


class InboxMessageOut(BaseModel):
    id: uuid.UUID
    received_at: datetime
    sender: str
    subject: str
    queued: int
    outcome: str

    @classmethod
    def from_entry(cls, entry: InboxEntry) -> Self:
        return cls(
            id=entry.id,
            received_at=entry.received_at,
            sender=entry.sender,
            subject=entry.subject,
            queued=entry.queued,
            outcome=entry.outcome,
        )


class InboxOut(BaseModel):
    enabled: bool
    address: str | None
    checked_at: datetime | None
    messages: list[InboxMessageOut]


class ChatMessageIn(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=4000)


class ChatIn(BaseModel):
    messages: list[ChatMessageIn] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def ends_with_a_question(self) -> Self:
        if self.messages[-1].role != "user":
            raise ValueError("the last message must come from the user")
        return self

    def history(self) -> list[Message]:
        return [Message(message.role, message.text) for message in self.messages]


class ChatStepOut(BaseModel):
    tool: str
    arguments: dict[str, Any]


class ChatDocumentOut(BaseModel):
    id: uuid.UUID
    label: str


class ChatOut(BaseModel):
    answer: str
    steps: list[ChatStepOut]
    documents: list[ChatDocumentOut]

    @classmethod
    def from_answer(cls, answer: Answer) -> Self:
        return cls(
            answer=answer.text,
            steps=[ChatStepOut(tool=step.tool, arguments=step.arguments) for step in answer.steps],
            documents=[ChatDocumentOut(id=document.id, label=document.label) for document in answer.documents],
        )
