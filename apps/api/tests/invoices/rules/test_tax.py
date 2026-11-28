from decimal import Decimal

from invoice_agent.invoices.rules import tax
from tests.factories import make_invoice, make_line_item


def test_accepts_tax_matching_line_rates() -> None:
    assert tax.check(make_invoice()) == []


def test_skips_invoices_without_line_rates() -> None:
    line = make_line_item(tax_rate=None)

    assert tax.check(make_invoice(line_items=(line,), tax_total=Decimal("123.45"))) == []


def test_accepts_tax_rounded_per_line_or_once_for_the_invoice() -> None:
    small_line = make_line_item(quantity=Decimal(1), unit_price=Decimal("0.03"), amount=Decimal("0.03"))
    lines = (small_line,) * 10

    assert tax.check(make_invoice(line_items=lines, tax_total=Decimal("0.10"))) == []
    assert tax.check(make_invoice(line_items=lines, tax_total=Decimal("0.06"))) == []
    assert tax.check(make_invoice(line_items=lines, tax_total=Decimal("0.08"))) != []


def test_reports_tax_that_does_not_match_the_rates() -> None:
    [issue] = tax.check(make_invoice(tax_total=Decimal("200.00")))

    assert (issue.code, issue.field) == ("tax_mismatch", "tax_total")
    assert "240.00" in issue.message
