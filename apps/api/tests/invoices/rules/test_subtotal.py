from decimal import Decimal

from invoice_agent.invoices.rules import subtotal
from tests.factories import make_invoice


def test_accepts_subtotal_equal_to_the_sum_of_lines() -> None:
    assert subtotal.check(make_invoice()) == []


def test_reports_subtotal_that_differs_from_the_lines() -> None:
    [issue] = subtotal.check(make_invoice(subtotal=Decimal("1100.00")))

    assert (issue.code, issue.field) == ("subtotal_mismatch", "subtotal")
