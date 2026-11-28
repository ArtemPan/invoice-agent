from datetime import date
from decimal import Decimal

from invoice_agent.invoices.models import Currency
from invoice_factory.formatting import STYLES, continental, continental_quantity, long_date, quantity, rate


def test_formats_money_the_way_each_template_prints_it() -> None:
    amount = Decimal("1234.5")

    printed = {name: style.money(amount, Currency.EUR) for name, style in STYLES.items()}

    assert printed == {
        "classic": "€1,234.50",
        "modern": "€ 1,234.50",
        "minimal": "1.234,50 €",
        "us_bill_to": "€1,234.50",
        "uk_vat": "1,234.50",
    }


def test_formats_numbers_and_dates() -> None:
    assert continental(Decimal("1234567.891")) == "1.234.567,89"
    assert (quantity(Decimal("2000")), quantity(Decimal("7.5"))) == ("2,000", "7.5")
    assert continental_quantity(Decimal("7.5")) == "7,5"
    assert long_date(date(2026, 11, 3)) == "3 November 2026"
    assert rate(Decimal("8.875")) == "8.875%"
    assert rate(Decimal("20.00")) == "20%"
