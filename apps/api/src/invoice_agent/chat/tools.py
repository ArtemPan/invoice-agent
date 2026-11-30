import uuid
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

from invoice_agent.invoices.history import key, price_changes
from invoice_agent.invoices.models import Currency
from invoice_agent.invoices.records import DocumentRecord
from invoice_agent.invoices.statuses import DocumentStatus

type Json = dict[str, Any]

STATUSES = Literal["valid", "needs_review", "approved"]


@dataclass(frozen=True)
class DocumentRef:
    id: uuid.UUID
    label: str


@dataclass
class ToolOutput:
    result: Json
    documents: list[DocumentRef] = field(default_factory=list[DocumentRef])


class InvoiceFilter(BaseModel):
    supplier: str | None = Field(default=None, description="Part of the supplier name, any case.")
    issued_from: date | None = Field(default=None, description="Earliest issue date, YYYY-MM-DD.")
    issued_to: date | None = Field(default=None, description="Latest issue date, YYYY-MM-DD.")
    currency: Currency | None = None


class SearchInvoices(InvoiceFilter):
    status: STATUSES | None = Field(default=None, description="valid, needs_review or approved.")
    min_total: Decimal | None = None
    max_total: Decimal | None = None
    limit: int = Field(default=20, ge=1, le=50)


class SpendingBySupplier(InvoiceFilter):
    pass


class PriceChanges(BaseModel):
    supplier: str | None = Field(default=None, description="Part of the supplier name, any case.")
    since: date | None = Field(default=None, description="Only changes on invoices issued on or after this date.")
    only_increases: bool = False


class InvoiceDetails(BaseModel):
    invoice_number: str = Field(description="The invoice number as printed, for example INV-2026-1679.")


class NeedsAttention(BaseModel):
    pass


def money(value: Decimal) -> str:
    return f"{value:.2f}"


def ref(record: DocumentRecord) -> DocumentRef:
    invoice = record.invoice
    label = f"{invoice.invoice_number} · {invoice.supplier.name}" if invoice else record.filename
    return DocumentRef(record.id, label)


def matches(record: DocumentRecord, wanted: InvoiceFilter) -> bool:
    invoice = record.invoice
    if invoice is None:
        return False
    if wanted.supplier and key(wanted.supplier) not in key(invoice.supplier.name):
        return False
    if wanted.issued_from and invoice.issue_date < wanted.issued_from:
        return False
    if wanted.issued_to and invoice.issue_date > wanted.issued_to:
        return False
    return wanted.currency is None or invoice.currency is wanted.currency


def summary(record: DocumentRecord) -> Json:
    invoice = record.invoice
    assert invoice is not None
    return {
        "invoice_number": invoice.invoice_number,
        "supplier": invoice.supplier.name,
        "issue_date": invoice.issue_date.isoformat(),
        "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
        "currency": invoice.currency.value,
        "total": money(invoice.total),
        "status": record.status.value,
        "problems": [issue.code for issue in record.issues],
    }


def search_invoices(records: Sequence[DocumentRecord], args: SearchInvoices) -> ToolOutput:
    found = [
        record
        for record in records
        if matches(record, args)
        and (args.status is None or record.status.value == args.status)
        and (args.min_total is None or (record.invoice and record.invoice.total >= args.min_total))
        and (args.max_total is None or (record.invoice and record.invoice.total <= args.max_total))
    ]
    found.sort(key=lambda record: record.invoice.issue_date if record.invoice else date.min, reverse=True)
    shown = found[: args.limit]
    return ToolOutput(
        {"count": len(found), "shown": len(shown), "invoices": [summary(record) for record in shown]},
        [ref(record) for record in shown],
    )


def spending_by_supplier(records: Sequence[DocumentRecord], args: SpendingBySupplier) -> ToolOutput:
    rows: dict[tuple[str, Currency], dict[str, Any]] = defaultdict(
        lambda: {"invoices": 0, "total": Decimal(0), "tax": Decimal(0), "awaiting_review": 0}
    )
    totals: dict[Currency, Decimal] = defaultdict(Decimal)
    for record in records:
        invoice = record.invoice
        if invoice is None or not matches(record, args):
            continue
        row = rows[(invoice.supplier.name, invoice.currency)]
        row["invoices"] += 1
        row["total"] += invoice.total
        row["tax"] += invoice.tax_total
        row["awaiting_review"] += record.status is DocumentStatus.NEEDS_REVIEW
        totals[invoice.currency] += invoice.total
    ordered = sorted(rows.items(), key=lambda item: item[1]["total"], reverse=True)
    return ToolOutput(
        {
            "suppliers": [
                {
                    "supplier": supplier,
                    "currency": currency.value,
                    "invoices": row["invoices"],
                    "total": money(row["total"]),
                    "tax": money(row["tax"]),
                    "awaiting_review": row["awaiting_review"],
                }
                for (supplier, currency), row in ordered
            ],
            "total_by_currency": {currency.value: money(total) for currency, total in totals.items()},
        }
    )


def list_price_changes(records: Sequence[DocumentRecord], args: PriceChanges) -> ToolOutput:
    changes = [
        change
        for change in price_changes(records)
        if (args.supplier is None or key(args.supplier) in key(change.supplier))
        and (args.since is None or change.after.issued >= args.since)
        and (not args.only_increases or change.share > 0)
    ]
    by_id = {record.id: record for record in records}
    documents = [ref(by_id[change.after.document_id]) for change in changes if change.after.document_id in by_id]
    return ToolOutput(
        {
            "changes": [
                {
                    "supplier": change.supplier,
                    "item": change.description,
                    "currency": change.currency.value,
                    "before": f"{change.before.unit_price.normalize():f}",
                    "before_invoice": change.before.invoice_number,
                    "before_date": change.before.issued.isoformat(),
                    "now": f"{change.after.unit_price.normalize():f}",
                    "now_invoice": change.after.invoice_number,
                    "now_date": change.after.issued.isoformat(),
                    "change_percent": f"{change.share * 100:.1f}",
                }
                for change in changes
            ]
        },
        list(dict.fromkeys(documents)),
    )


def invoice_details(records: Sequence[DocumentRecord], args: InvoiceDetails) -> ToolOutput:
    for record in records:
        invoice = record.invoice
        if invoice is None or key(invoice.invoice_number) != key(args.invoice_number):
            continue
        details = summary(record) | {
            "customer": invoice.customer.name,
            "purchase_order": invoice.purchase_order,
            "subtotal": money(invoice.subtotal),
            "discount": money(invoice.discount) if invoice.discount else None,
            "tax_total": money(invoice.tax_total),
            "lines": [
                {
                    "description": line.description,
                    "quantity": f"{line.quantity.normalize():f}",
                    "unit_price": f"{line.unit_price.normalize():f}",
                    "amount": money(line.amount),
                    "tax_rate": f"{line.tax_rate.normalize():f}" if line.tax_rate is not None else None,
                }
                for line in invoice.line_items
            ],
            "problems": [{"code": issue.code, "message": issue.message} for issue in record.issues],
        }
        return ToolOutput(details, [ref(record)])
    return ToolOutput({"error": f"no invoice numbered {args.invoice_number}"})


def needs_attention(records: Sequence[DocumentRecord], args: NeedsAttention) -> ToolOutput:
    waiting = [record for record in records if record.status is DocumentStatus.NEEDS_REVIEW and record.invoice]
    return ToolOutput(
        {
            "count": len(waiting),
            "invoices": [
                summary(record) | {"problems": [issue.message for issue in record.issues]} for record in waiting
            ],
        },
        [ref(record) for record in waiting],
    )


@dataclass(frozen=True)
class Tool[A: BaseModel]:
    name: str
    description: str
    arguments: type[A]
    run: Callable[[Sequence[DocumentRecord], A], ToolOutput]

    def parameters(self) -> Json:
        return self.arguments.model_json_schema()

    def call(self, records: Sequence[DocumentRecord], arguments: Json) -> ToolOutput:
        return self.run(records, self.arguments.model_validate(arguments))


TOOLS: tuple[Tool[Any], ...] = (
    Tool(
        "search_invoices",
        "Find invoices by supplier, status, issue dates, currency or total. Returns them newest first.",
        SearchInvoices,
        search_invoices,
    ),
    Tool(
        "spending_by_supplier",
        "Add up invoice totals and tax per supplier and currency for a period. Use it for any question about "
        "how much was spent or billed.",
        SpendingBySupplier,
        spending_by_supplier,
    ),
    Tool(
        "price_changes",
        "List unit prices that changed between two invoices from the same supplier.",
        PriceChanges,
        list_price_changes,
    ),
    Tool(
        "invoice_details",
        "Show one invoice with its lines, totals and any problems the checks found.",
        InvoiceDetails,
        invoice_details,
    ),
    Tool(
        "needs_attention",
        "List invoices waiting for review and why.",
        NeedsAttention,
        needs_attention,
    ),
)

TOOLS_BY_NAME = {tool.name: tool for tool in TOOLS}
