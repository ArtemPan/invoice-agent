import re
from datetime import date
from decimal import Decimal, InvalidOperation

from invoice_agent.invoices.models import Currency


class ParseError(ValueError):
    pass


CURRENCY_SYMBOLS = {"$": Currency.USD, "€": Currency.EUR, "£": Currency.GBP}
NUMBER_NOISE = re.compile(r"[\s,$€£%]|USD|EUR|GBP", re.IGNORECASE)


def parse_text(raw: str) -> str:
    return " ".join(raw.split())


def parse_decimal(raw: str) -> Decimal:
    cleaned = NUMBER_NOISE.sub("", raw)
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        raise ParseError(f"{raw!r} is not a number") from None


def parse_date(raw: str) -> date:
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        raise ParseError(f"{raw!r} is not a date in YYYY-MM-DD format") from None


def parse_currency(raw: str) -> Currency:
    value = raw.strip()
    if value in CURRENCY_SYMBOLS:
        return CURRENCY_SYMBOLS[value]
    try:
        return Currency(value.upper())
    except ValueError:
        raise ParseError(f"{raw!r} is not a supported currency") from None


def parse_discount(text: str) -> Decimal:
    return abs(parse_decimal(text))
