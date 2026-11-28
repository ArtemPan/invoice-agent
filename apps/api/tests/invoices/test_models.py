from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from invoice_agent.invoices.models import Currency, Invoice, Party
from tests.factories import make_invoice

INVOICE_JSON = """
{
  "invoice_number": "INV-1042",
  "issue_date": "2026-11-03",
  "currency": "EUR",
  "supplier": {"name": "Northwind Office Supply"},
  "customer": {"name": "Harbour Analytics"},
  "line_items": [
    {"description": "Desk", "quantity": "1", "unit_price": "0.10", "amount": "0.10"},
    {"description": "Chair", "quantity": "1", "unit_price": "0.20", "amount": "0.20"}
  ],
  "subtotal": "0.30",
  "tax_total": "0",
  "total": "0.30"
}
"""


def test_reads_money_and_dates_from_json() -> None:
    invoice = Invoice.model_validate_json(INVOICE_JSON)

    assert invoice.currency is Currency.EUR
    assert invoice.issue_date == date(2026, 11, 3)
    assert sum(line.amount for line in invoice.line_items) == invoice.subtotal == Decimal("0.30")


def test_rejects_float_money_in_python_code() -> None:
    with pytest.raises(ValidationError) as error:
        make_invoice(total=1440.0)

    assert error.value.errors()[0]["loc"] == ("total",)


def test_rejects_unsupported_currency() -> None:
    with pytest.raises(ValidationError):
        Invoice.model_validate_json(INVOICE_JSON.replace('"EUR"', '"PLN"'))


def test_invoice_cannot_be_changed_after_creation() -> None:
    invoice = make_invoice()

    for field in ("total", "currency"):
        with pytest.raises(ValidationError):
            setattr(invoice, field, None)

    assert isinstance(invoice.line_items, tuple)


def test_party_needs_a_name() -> None:
    with pytest.raises(ValidationError):
        Party(name="")


def test_invoice_needs_at_least_one_line() -> None:
    with pytest.raises(ValidationError):
        make_invoice(line_items=())
