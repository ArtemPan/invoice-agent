from decimal import Decimal

from invoice_agent.extraction.normalise import normalise
from invoice_agent.extraction.schema import ExtractedLineItem
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from tests.factories import make_extracted_invoice, make_invoice


def issue_fields(result: Invoice | list[Issue]) -> list[tuple[str, str]]:
    assert isinstance(result, list)
    return [(issue.code, issue.field) for issue in result]


def test_turns_model_output_into_a_domain_invoice() -> None:
    assert normalise(make_extracted_invoice()) == make_invoice()


def test_reports_a_missing_required_field() -> None:
    result = normalise(make_extracted_invoice(invoice_number="  "))

    assert issue_fields(result) == [("missing_field", "invoice_number")]


def test_reports_a_missing_party_by_its_name_field() -> None:
    result = normalise(make_extracted_invoice(supplier=None))

    assert issue_fields(result) == [("missing_field", "supplier.name")]


def test_points_at_the_unreadable_value_inside_a_line() -> None:
    lines = [
        ExtractedLineItem(description="Desk", quantity="1", unit_price="900", amount="900"),
        ExtractedLineItem(description="Arm", quantity="1", unit_price="see above", amount="300"),
    ]

    result = normalise(make_extracted_invoice(line_items=lines))

    assert issue_fields(result) == [("unreadable_field", "line_items[1].unit_price")]


def test_collects_every_problem_in_one_pass() -> None:
    result = normalise(make_extracted_invoice(line_items=[], issue_date="03/11/2026", total=None))

    assert issue_fields(result) == [
        ("missing_field", "line_items"),
        ("unreadable_field", "issue_date"),
        ("missing_field", "total"),
    ]


def test_keeps_a_discount_as_a_positive_amount_and_the_totals_rate() -> None:
    result = normalise(make_extracted_invoice(discount="-€120.00", tax_rate="20%"))

    assert isinstance(result, Invoice)
    assert (result.discount, result.tax_rate) == (Decimal("120.00"), Decimal("20"))


def test_leaves_discount_and_totals_rate_empty_when_not_printed() -> None:
    result = normalise(make_extracted_invoice())

    assert isinstance(result, Invoice)
    assert (result.discount, result.tax_rate) == (None, None)
