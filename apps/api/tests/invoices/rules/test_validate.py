from datetime import date
from decimal import Decimal

from invoice_agent.invoices.rules import validate
from tests.factories import make_invoice

TODAY = date(2026, 11, 28)


def test_finds_nothing_on_a_correct_invoice() -> None:
    assert validate(make_invoice(), TODAY) == []


def test_collects_issues_from_every_rule() -> None:
    invoice = make_invoice(
        subtotal=Decimal("1000.00"),
        total=Decimal("2000.00"),
        due_date=date(2026, 1, 1),
    )

    codes = [issue.code for issue in validate(invoice, TODAY)]

    assert codes == ["subtotal_mismatch", "total_mismatch", "due_before_issue"]
