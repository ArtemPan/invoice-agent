from decimal import Decimal

from invoice_agent.invoices.rules import total
from tests.factories import make_invoice


def test_accepts_total_equal_to_subtotal_plus_tax() -> None:
    assert total.check(make_invoice()) == []


def test_reports_total_that_does_not_add_up() -> None:
    [issue] = total.check(make_invoice(total=Decimal("1400.00")))

    assert (issue.code, issue.field) == ("total_mismatch", "total")
    assert issue.message == "subtotal plus tax is 1440.00, the invoice says 1400.00"


def test_takes_a_discount_off_before_adding_tax() -> None:
    invoice = make_invoice(discount=Decimal("120.00"), tax_total=Decimal("216.00"), total=Decimal("1296.00"))

    assert total.check(invoice) == []
    [issue] = total.check(invoice.model_copy(update={"total": Decimal("1416.00")}))
    assert issue.message == "subtotal less the 120.00 discount plus tax is 1296.00, the invoice says 1416.00"
