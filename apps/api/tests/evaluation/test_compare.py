from collections.abc import Mapping
from decimal import Decimal

from invoice_agent.evaluation.compare import compare_invoice
from invoice_agent.invoices.models import Party
from tests.factories import make_invoice, make_line_item


def wrong_fields(expected_overrides: Mapping[str, object], actual_overrides: Mapping[str, object]) -> list[str]:
    checks = compare_invoice(make_invoice(**expected_overrides), make_invoice(**actual_overrides))
    return [check.field for check in checks if not check.correct]


def test_identical_invoices_have_no_wrong_fields() -> None:
    assert wrong_fields({}, {}) == []


def test_text_ignores_case_and_extra_spaces() -> None:
    expected = {"supplier": Party(name="Northwind Office Supply Ltd", tax_id="GB 123 4567 89")}
    actual = {"supplier": Party(name="NORTHWIND  office supply ltd", tax_id="gb123456789")}

    assert wrong_fields(expected, actual) == []


def test_addresses_ignore_punctuation_and_line_breaks() -> None:
    expected = {"customer": Party(name="Harbour Analytics Ltd", address="2 Dock Street, Bristol BS1 6QJ")}
    actual = {"customer": Party(name="Harbour Analytics Ltd", address="2 Dock Street\nBristol BS1 6QJ")}

    assert wrong_fields(expected, actual) == []


def test_amounts_must_match_exactly() -> None:
    assert wrong_fields({}, {"total": Decimal("1440.01")}) == ["total"]


def test_lines_are_compared_by_position_and_missing_lines_count_as_wrong() -> None:
    one_line = (make_line_item(),)

    fields = wrong_fields({}, {"line_items": one_line})

    assert fields == ["line.description", "line.quantity", "line.unit_price", "line.amount", "line.tax_rate"]


def test_every_field_is_wrong_when_nothing_was_extracted() -> None:
    checks = compare_invoice(make_invoice(), None)

    assert checks and not any(check.correct for check in checks)


def test_scores_the_discount_and_the_totals_rate() -> None:
    expected = make_invoice(discount=Decimal("120.00"), tax_rate=Decimal("20"))
    missed = make_invoice()

    wrong = {check.field for check in compare_invoice(expected, missed) if not check.correct}

    assert wrong == {"discount", "tax_rate"}
