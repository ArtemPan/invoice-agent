from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from invoice_agent.invoices.models import Currency

SYMBOLS = {Currency.USD: "$", Currency.EUR: "€", Currency.GBP: "£"}


def grouped(value: Decimal) -> str:
    return f"{value:,.2f}"


def continental(value: Decimal) -> str:
    return grouped(value).replace(",", " ").replace(".", ",").replace(" ", ".")


def symbol_first(value: Decimal, currency: Currency) -> str:
    return f"{SYMBOLS[currency]}{grouped(value)}"


def symbol_spaced(value: Decimal, currency: Currency) -> str:
    return f"{SYMBOLS[currency]} {grouped(value)}"


def symbol_last_continental(value: Decimal, currency: Currency) -> str:
    return f"{continental(value)} {SYMBOLS[currency]}"


def number_only(value: Decimal, _: Currency) -> str:
    return grouped(value)


def quantity(value: Decimal) -> str:
    return f"{value:,}" if value == value.to_integral_value() else f"{value:.1f}"


def continental_quantity(value: Decimal) -> str:
    return quantity(value).replace(",", " ").replace(".", ",").replace(" ", ".")


def long_date(value: date) -> str:
    return f"{value.day} {value:%B %Y}"


@dataclass(frozen=True)
class Style:
    date: Callable[[date], str]
    money: Callable[[Decimal, Currency], str]
    quantity: Callable[[Decimal], str] = quantity


STYLES: dict[str, Style] = {
    "classic": Style(date=lambda value: f"{value:%d/%m/%Y}", money=symbol_first),
    "modern": Style(date=long_date, money=symbol_spaced),
    "minimal": Style(
        date=lambda value: f"{value:%d.%m.%Y}", money=symbol_last_continental, quantity=continental_quantity
    ),
    "us_bill_to": Style(date=lambda value: f"{value:%m/%d/%Y}", money=symbol_first),
    "uk_vat": Style(date=lambda value: f"{value:%d %b %Y}", money=number_only),
}


def rate(value: Decimal) -> str:
    return f"{value.normalize():f}%"
