from decimal import Decimal

import pytest

from invoice_agent.invoices.money import amounts_match, round_money


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2.675", "2.68"),
        ("2.665", "2.67"),
        ("-2.675", "-2.68"),
        ("1.004", "1.00"),
        ("10", "10.00"),
    ],
)
def test_rounds_half_up_to_cents(value: str, expected: str) -> None:
    assert round_money(Decimal(value)) == Decimal(expected)


@pytest.mark.parametrize(
    ("actual", "expected", "match"),
    [
        ("100.00", "100.00", True),
        ("100.00", "100.01", True),
        ("100.01", "100.00", True),
        ("100.00", "100.02", False),
        ("100.00", "100.011", False),
    ],
)
def test_allows_one_cent_of_difference(actual: str, expected: str, match: bool) -> None:
    assert amounts_match(Decimal(actual), Decimal(expected)) is match
