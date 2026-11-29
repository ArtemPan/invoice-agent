import csv
import io
from collections.abc import Iterable, Iterator
from decimal import Decimal

from invoice_agent.invoices.records import DocumentRecord

HEADER = (
    "document_id",
    "status",
    "invoice_number",
    "issue_date",
    "due_date",
    "currency",
    "supplier_name",
    "supplier_tax_id",
    "customer_name",
    "purchase_order",
    "line_number",
    "description",
    "quantity",
    "unit_price",
    "line_amount",
    "line_tax_rate",
    "subtotal",
    "discount",
    "tax_rate",
    "tax_total",
    "total",
)

type Cell = str | Decimal | int | None


def cell(value: Cell) -> str:
    return "" if value is None else str(value)


def plain(value: Decimal | None) -> str | None:
    return None if value is None else f"{value.normalize():f}"


def price(value: Decimal) -> str:
    whole, _, fraction = f"{value.normalize():f}".partition(".")
    return f"{whole}.{fraction.ljust(2, '0')}"


def invoice_rows(records: Iterable[DocumentRecord]) -> Iterator[list[str]]:
    for record in records:
        invoice = record.invoice
        if invoice is None:
            continue
        for number, line in enumerate(invoice.line_items, start=1):
            values: list[Cell] = [
                str(record.id),
                record.status.value,
                invoice.invoice_number,
                invoice.issue_date.isoformat(),
                invoice.due_date.isoformat() if invoice.due_date else None,
                invoice.currency.value,
                invoice.supplier.name,
                invoice.supplier.tax_id,
                invoice.customer.name,
                invoice.purchase_order,
                number,
                line.description,
                plain(line.quantity),
                price(line.unit_price),
                line.amount,
                plain(line.tax_rate),
                invoice.subtotal,
                invoice.discount,
                plain(invoice.tax_rate),
                invoice.tax_total,
                invoice.total,
            ]
            yield [cell(value) for value in values]


def to_csv(records: Iterable[DocumentRecord]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(HEADER)
    writer.writerows(invoice_rows(records))
    return buffer.getvalue()
