from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
TOLERANCE = CENT


def round_money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def amounts_match(actual: Decimal, expected: Decimal) -> bool:
    return abs(actual - expected) <= TOLERANCE
