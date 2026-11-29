from decimal import Decimal

from invoice_agent.invoices.export import plain, price


def test_writes_quantities_and_rates_without_trailing_zeros() -> None:
    assert plain(Decimal("2.0000")) == "2"
    assert plain(Decimal("11.5000")) == "11.5"
    assert plain(Decimal("100.00")) == "100"
    assert plain(None) is None


def test_writes_prices_with_at_least_two_decimals() -> None:
    assert price(Decimal("450.0000")) == "450.00"
    assert price(Decimal("0.1235")) == "0.1235"
    assert price(Decimal("7.7000")) == "7.70"
