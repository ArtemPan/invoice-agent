from decimal import Decimal

from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.money import amounts_match, round_money

PERCENT = Decimal(100)

UNCHECKED = Issue.error(
    "tax_unchecked",
    "tax_total",
    "no tax rate was found on the lines or in the totals, so the tax cannot be checked; "
    "read the rate printed on each line or next to the tax total",
)


def check(invoice: Invoice) -> list[Issue]:
    rated_lines = [(line.amount, line.tax_rate) for line in invoice.line_items if line.tax_rate is not None]
    if rated_lines:
        accepted = taxes_from_lines(rated_lines, discount_share(invoice))
        source = "line rates"
    elif invoice.tax_rate is not None:
        accepted = [round_money(invoice.taxable_amount * invoice.tax_rate / PERCENT)]
        source = f"the {invoice.tax_rate.normalize()}% rate in the totals"
    elif invoice.tax_total == 0:
        return []
    else:
        return [UNCHECKED]

    if any(amounts_match(invoice.tax_total, expected) for expected in accepted):
        return []
    return [
        Issue.error(
            "tax_mismatch",
            "tax_total",
            f"tax from {source} is {accepted[0]}, the invoice says {invoice.tax_total}",
        )
    ]


def discount_share(invoice: Invoice) -> Decimal:
    if not invoice.discount or not invoice.subtotal:
        return Decimal(1)
    return invoice.taxable_amount / invoice.subtotal


def taxes_from_lines(rated_lines: list[tuple[Decimal, Decimal]], share: Decimal) -> list[Decimal]:
    taxes = [amount * share * rate / PERCENT for amount, rate in rated_lines]
    rounded_once = round_money(sum(taxes, start=Decimal(0)))
    rounded_per_line = sum((round_money(tax) for tax in taxes), start=Decimal(0))
    return [rounded_once, rounded_per_line]
