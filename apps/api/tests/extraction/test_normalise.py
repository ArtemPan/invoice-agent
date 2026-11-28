from invoice_agent.extraction.normalise import normalise
from invoice_agent.extraction.schema import ExtractedInvoice, ExtractedLineItem, ExtractedParty
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from tests.factories import make_invoice


def extracted_invoice(**overrides: object) -> ExtractedInvoice:
    fields: dict[str, object] = {
        "invoice_number": "INV-1042",
        "issue_date": "2026-11-03",
        "due_date": "2026-12-03",
        "currency": "GBP",
        "supplier": ExtractedParty(name="Northwind Office Supply Ltd", tax_id="GB123456789"),
        "customer": ExtractedParty(name="Harbour Analytics Ltd"),
        "line_items": [
            ExtractedLineItem(
                description="Standing desk", quantity="2", unit_price="450.00", amount="900.00", tax_rate="20"
            ),
            ExtractedLineItem(
                description="Monitor arm", quantity="4", unit_price="75.00", amount="300.00", tax_rate="20%"
            ),
        ],
        "subtotal": "1,200.00",
        "tax_total": "£240.00",
        "total": "1440.00",
    }
    return ExtractedInvoice.model_validate(fields | overrides)


def issue_fields(result: Invoice | list[Issue]) -> list[tuple[str, str]]:
    assert isinstance(result, list)
    return [(issue.code, issue.field) for issue in result]


def test_turns_model_output_into_a_domain_invoice() -> None:
    assert normalise(extracted_invoice()) == make_invoice()


def test_reports_a_missing_required_field() -> None:
    result = normalise(extracted_invoice(invoice_number="  "))

    assert issue_fields(result) == [("missing_field", "invoice_number")]


def test_reports_a_missing_party_by_its_name_field() -> None:
    result = normalise(extracted_invoice(supplier=None))

    assert issue_fields(result) == [("missing_field", "supplier.name")]


def test_points_at_the_unreadable_value_inside_a_line() -> None:
    lines = [
        ExtractedLineItem(description="Desk", quantity="1", unit_price="900", amount="900"),
        ExtractedLineItem(description="Arm", quantity="1", unit_price="see above", amount="300"),
    ]

    result = normalise(extracted_invoice(line_items=lines))

    assert issue_fields(result) == [("unreadable_field", "line_items[1].unit_price")]


def test_collects_every_problem_in_one_pass() -> None:
    result = normalise(extracted_invoice(line_items=[], issue_date="03/11/2026", total=None))

    assert issue_fields(result) == [
        ("missing_field", "line_items"),
        ("unreadable_field", "issue_date"),
        ("missing_field", "total"),
    ]
