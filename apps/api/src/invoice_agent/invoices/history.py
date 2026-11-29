import re
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from invoice_agent.invoices.issues import Issue, Severity
from invoice_agent.invoices.models import Currency, Invoice, Party
from invoice_agent.invoices.records import DocumentRecord
from invoice_agent.invoices.statuses import DocumentStatus

PRICE_ALERT_SHARE = Decimal("0.05")
ADDS_UP = (DocumentStatus.VALID, DocumentStatus.NEEDS_REVIEW, DocumentStatus.APPROVED)
NOT_LETTERS_OR_DIGITS = re.compile(r"[\W_]+")


def key(value: str | None) -> str:
    return NOT_LETTERS_OR_DIGITS.sub("", (value or "").casefold())


def adds_up(record: DocumentRecord) -> bool:
    return (
        record.invoice is not None
        and record.status in ADDS_UP
        and all(issue.severity is Severity.WARNING for issue in record.issues)
    )


def same_supplier(first: Party, second: Party) -> bool:
    if first.tax_id and second.tax_id:
        return key(first.tax_id) == key(second.tax_id)
    return key(first.name) == key(second.name)


def day(value: date) -> str:
    return f"{value.day} {value:%b %Y}"


def percent(share: Decimal) -> str:
    return f"{share * 100:.1f}"


@dataclass(frozen=True)
class PricePoint:
    document_id: uuid.UUID
    invoice_number: str
    issued: date
    unit_price: Decimal


@dataclass(frozen=True)
class PriceChange:
    supplier: str
    description: str
    currency: Currency
    before: PricePoint
    after: PricePoint

    @property
    def share(self) -> Decimal:
        return (self.after.unit_price - self.before.unit_price) / self.before.unit_price


def duplicate_issues(invoice: Invoice, others: Iterable[DocumentRecord]) -> list[Issue]:
    for other in others:
        earlier = other.invoice
        if earlier is None or key(earlier.invoice_number) != key(invoice.invoice_number):
            continue
        if not same_supplier(earlier.supplier, invoice.supplier):
            continue
        return [
            Issue.warning(
                "possible_duplicate",
                "invoice_number",
                f"invoice {invoice.invoice_number} from {invoice.supplier.name} was already received "
                f"on {day(other.created_at.date())} as {other.filename}",
            )
        ]
    return []


def latest_prices(invoice: Invoice, others: Iterable[DocumentRecord]) -> dict[str, PricePoint]:
    earlier = [
        other
        for other in others
        if adds_up(other)
        and other.invoice is not None
        and other.invoice.currency is invoice.currency
        and other.invoice.issue_date < invoice.issue_date
        and same_supplier(other.invoice.supplier, invoice.supplier)
    ]
    prices: dict[str, PricePoint] = {}
    for other in sorted(earlier, key=lambda record: record.invoice.issue_date if record.invoice else date.min):
        assert other.invoice is not None
        for line in other.invoice.line_items:
            prices[key(line.description)] = PricePoint(
                other.id, other.invoice.invoice_number, other.invoice.issue_date, line.unit_price
            )
    return prices


def price_issues(invoice: Invoice, others: Sequence[DocumentRecord]) -> list[Issue]:
    previous = latest_prices(invoice, others)
    issues: list[Issue] = []
    for index, line in enumerate(invoice.line_items):
        before = previous.get(key(line.description))
        if before is None or before.unit_price <= 0:
            continue
        share = (line.unit_price - before.unit_price) / before.unit_price
        if share < PRICE_ALERT_SHARE:
            continue
        issues.append(
            Issue.warning(
                "price_increase",
                f"line_items[{index}].unit_price",
                f"{line.description} cost {before.unit_price.normalize():f} on invoice {before.invoice_number} "
                f"of {day(before.issued)}, now {line.unit_price.normalize():f}, up {percent(share)}%",
            )
        )
    return issues


def history_issues(invoice: Invoice, others: Sequence[DocumentRecord]) -> list[Issue]:
    return duplicate_issues(invoice, others) + price_issues(invoice, others)


def price_changes(records: Iterable[DocumentRecord]) -> list[PriceChange]:
    trusted = sorted(
        (record for record in records if adds_up(record)),
        key=lambda record: (record.invoice.issue_date if record.invoice else date.min, record.created_at),
    )
    seen: dict[tuple[str, str, Currency], PricePoint] = {}
    changes: list[PriceChange] = []
    for record in trusted:
        invoice = record.invoice
        assert invoice is not None
        supplier = key(invoice.supplier.tax_id) or key(invoice.supplier.name)
        for line in invoice.line_items:
            point = PricePoint(record.id, invoice.invoice_number, invoice.issue_date, line.unit_price)
            item = (supplier, key(line.description), invoice.currency)
            before = seen.get(item)
            changed = before is not None and before.unit_price != line.unit_price
            if before is not None and changed and before.unit_price > 0 and before.document_id != record.id:
                changes.append(PriceChange(invoice.supplier.name, line.description, invoice.currency, before, point))
            seen[item] = point
    return sorted(changes, key=lambda change: change.after.issued, reverse=True)
