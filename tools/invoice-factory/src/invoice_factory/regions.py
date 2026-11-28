import random
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from invoice_agent.invoices.models import Currency


def ein(rng: random.Random) -> str:
    return f"{rng.randint(10, 99)}-{rng.randint(1_000_000, 9_999_999)}"


def uk_vat(rng: random.Random) -> str:
    digits = f"{rng.randint(100_000_000, 999_999_999)}"
    return f"GB {digits[:3]} {digits[3:7]} {digits[7:]}"


def eu_vat(prefix: str, length: int, suffix: str = "") -> Callable[[random.Random], str]:
    def generate(rng: random.Random) -> str:
        return f"{prefix}{rng.randint(10 ** (length - 1), 10**length - 1)}{suffix}"

    return generate


@dataclass(frozen=True)
class Region:
    code: str
    locale: str
    currency: Currency
    vat_rate: Decimal | None
    tax_id: Callable[[random.Random], str]


REGIONS: dict[str, Region] = {
    "us": Region("us", "en_US", Currency.USD, None, ein),
    "uk": Region("uk", "en_GB", Currency.GBP, Decimal(20), uk_vat),
    "ie": Region("ie", "en_IE", Currency.EUR, Decimal(23), eu_vat("IE", 7, "W")),
    "de": Region("de", "de_DE", Currency.EUR, Decimal(19), eu_vat("DE", 9)),
    "fr": Region("fr", "fr_FR", Currency.EUR, Decimal(20), eu_vat("FR", 11)),
    "nl": Region("nl", "nl_NL", Currency.EUR, Decimal(21), eu_vat("NL", 9, "B01")),
}

US_SALES_TAX_RATES = (Decimal("4"), Decimal("6.25"), Decimal("7"), Decimal("8.875"))
