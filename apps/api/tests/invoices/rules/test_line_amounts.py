from decimal import Decimal

from invoice_agent.invoices.rules import line_amounts
from tests.factories import make_invoice, make_line_item


def test_accepts_lines_where_quantity_times_price_is_the_amount() -> None:
    assert line_amounts.check(make_invoice()) == []


def test_accepts_a_line_rounded_to_the_cent() -> None:
    line = make_line_item(quantity=Decimal("3"), unit_price=Decimal("0.3333"), amount=Decimal("1.00"))

    assert line_amounts.check(make_invoice(line_items=(line,))) == []


def test_points_at_the_line_that_does_not_add_up() -> None:
    broken = make_line_item(quantity=Decimal("3"), unit_price=Decimal("75.00"), amount=Decimal("250.00"))
    invoice = make_invoice(line_items=(make_line_item(), broken))

    [issue] = line_amounts.check(invoice)

    assert issue.code == "line_amount_mismatch"
    assert issue.field == "line_items[1].amount"
    assert "225.00" in issue.message
