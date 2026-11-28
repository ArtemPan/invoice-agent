from collections.abc import Sequence
from decimal import Decimal
from enum import StrEnum

from invoice_agent.invoices.money import round_money

PERCENT = Decimal(100)


class TaxRounding(StrEnum):
    PER_LINE = "per_line"
    ONCE = "once"


def tax_for(amounts: Sequence[Decimal], rate: Decimal, rounding: TaxRounding) -> Decimal:
    raw = [amount * rate / PERCENT for amount in amounts]
    if rounding is TaxRounding.PER_LINE:
        return sum((round_money(tax) for tax in raw), start=Decimal(0))
    return round_money(sum(raw, start=Decimal(0)))
