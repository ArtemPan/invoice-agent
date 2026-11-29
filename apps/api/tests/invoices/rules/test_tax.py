from decimal import Decimal

from invoice_agent.invoices.rules import tax
from tests.factories import make_invoice, make_line_item

UNRATED = (make_line_item(tax_rate=None),)


def test_accepts_tax_matching_line_rates() -> None:
    assert tax.check(make_invoice()) == []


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


def test_checks_against_the_rate_in_the_totals_when_lines_show_none() -> None:
    invoice = make_invoice(line_items=UNRATED, subtotal=Decimal("900.00"), tax_rate=Decimal("19"))

    assert tax.check(invoice.model_copy(update={"tax_total": Decimal("171.00")})) == []
    [issue] = tax.check(invoice.model_copy(update={"tax_total": Decimal("176.00")}))
    assert issue.code == "tax_mismatch"
    assert issue.message == "tax from the 19% rate in the totals is 171.00, the invoice says 176.00"


def test_asks_for_a_rate_when_the_tax_cannot_be_checked() -> None:
    [issue] = tax.check(make_invoice(line_items=UNRATED, tax_total=Decimal("123.45")))

    assert (issue.code, issue.field) == ("tax_unchecked", "tax_total")
    assert "rate printed on each line" in issue.message


def test_needs_no_rate_when_there_is_no_tax() -> None:
    assert tax.check(make_invoice(line_items=UNRATED, tax_total=Decimal("0.00"))) == []


def test_charges_tax_on_the_amount_after_a_discount() -> None:
    discounted = make_invoice(discount=Decimal("120.00"), tax_total=Decimal("216.00"), total=Decimal("1296.00"))
    single_rate = make_invoice(
        line_items=UNRATED,
        subtotal=Decimal("900.00"),
        discount=Decimal("90.00"),
        tax_rate=Decimal("20"),
        tax_total=Decimal("162.00"),
    )

    assert tax.check(discounted) == []
    assert tax.check(single_rate) == []
    assert tax.check(discounted.model_copy(update={"tax_total": Decimal("240.00")}))[0].code == "tax_mismatch"
