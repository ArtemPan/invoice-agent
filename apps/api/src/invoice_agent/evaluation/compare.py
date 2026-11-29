import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from invoice_agent.invoices.models import Invoice, LineItem

type FieldValue = str | Decimal | date | None
type Matcher = Callable[[FieldValue, FieldValue], bool]

PUNCTUATION = re.compile(r"[^\w\s]")


def text_key(value: FieldValue) -> str | None:
    return None if value is None else " ".join(str(value).split()).casefold()


def same_text(expected: FieldValue, actual: FieldValue) -> bool:
    return text_key(expected) == text_key(actual)


def same_address(expected: FieldValue, actual: FieldValue) -> bool:
    def key(value: FieldValue) -> str | None:
        return None if value is None else text_key(PUNCTUATION.sub(" ", str(value)))

    return key(expected) == key(actual)


def same_identifier(expected: FieldValue, actual: FieldValue) -> bool:
    def key(value: FieldValue) -> str | None:
        return None if value is None else "".join(str(value).split()).casefold()

    return key(expected) == key(actual)


def same_value(expected: FieldValue, actual: FieldValue) -> bool:
    return expected == actual


@dataclass(frozen=True)
class Field[S]:
    name: str
    read: Callable[[S], FieldValue]
    matches: Matcher


@dataclass(frozen=True)
class FieldCheck:
    field: str
    expected: FieldValue
    actual: FieldValue
    correct: bool


INVOICE_FIELDS: tuple[Field[Invoice], ...] = (
    Field[Invoice]("invoice_number", lambda invoice: invoice.invoice_number, same_identifier),
    Field[Invoice]("issue_date", lambda invoice: invoice.issue_date, same_value),
    Field[Invoice]("due_date", lambda invoice: invoice.due_date, same_value),
    Field[Invoice]("currency", lambda invoice: invoice.currency.value, same_text),
    Field[Invoice]("purchase_order", lambda invoice: invoice.purchase_order, same_identifier),
    Field[Invoice]("supplier.name", lambda invoice: invoice.supplier.name, same_text),
    Field[Invoice]("supplier.address", lambda invoice: invoice.supplier.address, same_address),
    Field[Invoice]("supplier.tax_id", lambda invoice: invoice.supplier.tax_id, same_identifier),
    Field[Invoice]("supplier.email", lambda invoice: invoice.supplier.email, same_text),
    Field[Invoice]("customer.name", lambda invoice: invoice.customer.name, same_text),
    Field[Invoice]("customer.address", lambda invoice: invoice.customer.address, same_address),
    Field[Invoice]("customer.tax_id", lambda invoice: invoice.customer.tax_id, same_identifier),
    Field[Invoice]("subtotal", lambda invoice: invoice.subtotal, same_value),
    Field[Invoice]("discount", lambda invoice: invoice.discount, same_value),
    Field[Invoice]("tax_rate", lambda invoice: invoice.tax_rate, same_value),
    Field[Invoice]("tax_total", lambda invoice: invoice.tax_total, same_value),
    Field[Invoice]("total", lambda invoice: invoice.total, same_value),
)

LINE_FIELDS: tuple[Field[LineItem], ...] = (
    Field[LineItem]("line.description", lambda line: line.description, same_text),
    Field[LineItem]("line.quantity", lambda line: line.quantity, same_value),
    Field[LineItem]("line.unit_price", lambda line: line.unit_price, same_value),
    Field[LineItem]("line.amount", lambda line: line.amount, same_value),
    Field[LineItem]("line.tax_rate", lambda line: line.tax_rate, same_value),
)


def compare_invoice(expected: Invoice, actual: Invoice | None) -> list[FieldCheck]:
    checks = [compare_field(field, expected, actual) for field in INVOICE_FIELDS]
    actual_lines = actual.line_items if actual is not None else ()
    for position, expected_line in enumerate(expected.line_items):
        actual_line = actual_lines[position] if position < len(actual_lines) else None
        checks.extend(compare_field(field, expected_line, actual_line) for field in LINE_FIELDS)
    return checks


def compare_field[S](field: Field[S], expected: S, actual: S | None) -> FieldCheck:
    expected_value = field.read(expected)
    if actual is None:
        return FieldCheck(field.name, expected_value, None, correct=False)
    actual_value = field.read(actual)
    return FieldCheck(field.name, expected_value, actual_value, field.matches(expected_value, actual_value))
