from datetime import date
from decimal import Decimal

import pytest

from invoice_agent.extraction.parsing import ParseError, parse_currency, parse_date, parse_decimal, parse_text
from invoice_agent.invoices.models import Currency


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1234.56", "1234.56"),
        ("1,234.56", "1234.56"),
        ("$1,234.56", "1234.56"),
        ("£ 99.90", "99.90"),
        ("EUR 10", "10"),
        (" 0.30 ", "0.30"),
        ("20%", "20"),
        ("-15.00", "-15.00"),
    ],
)
def test_reads_numbers_written_the_way_invoices_write_them(raw: str, expected: str) -> None:
    assert parse_decimal(raw) == Decimal(expected)


@pytest.mark.parametrize("raw", ["12.3.4", "about 40", "n/a"])
def test_refuses_text_that_is_not_a_number(raw: str) -> None:
    with pytest.raises(ParseError, match="is not a number"):
        parse_decimal(raw)


def test_reads_iso_dates_only() -> None:
    assert parse_date("2026-11-03") == date(2026, 11, 3)

    with pytest.raises(ParseError):
        parse_date("03/11/2026")


@pytest.mark.parametrize(("raw", "expected"), [("usd", Currency.USD), (" EUR ", Currency.EUR), ("£", Currency.GBP)])
def test_reads_currency_codes_and_symbols(raw: str, expected: Currency) -> None:
    assert parse_currency(raw) is expected


def test_refuses_unsupported_currency() -> None:
    with pytest.raises(ParseError, match="not a supported currency"):
        parse_currency("PLN")


def test_collapses_whitespace_in_text() -> None:
    assert parse_text("  Northwind \n Office   Supply ") == "Northwind Office Supply"
