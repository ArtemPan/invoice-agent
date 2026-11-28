from decimal import Decimal

from invoice_agent.invoices.rules import total
from tests.factories import make_invoice


def test_accepts_total_equal_to_subtotal_plus_tax() -> None:
    assert total.check(make_invoice()) == []


def test_reports_total_that_does_not_add_up() -> None:
    [issue] = total.check(make_invoice(total=Decimal("1400.00")))

    assert (issue.code, issue.field) == ("total_mismatch", "total")
