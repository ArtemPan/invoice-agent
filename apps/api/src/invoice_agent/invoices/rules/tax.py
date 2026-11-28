from decimal import Decimal

from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.money import amounts_match, round_money

PERCENT = Decimal(100)


def check(invoice: Invoice) -> list[Issue]:
    line_taxes = [line.amount * line.tax_rate / PERCENT for line in invoice.line_items if line.tax_rate is not None]
    if not line_taxes:
        return []

    rounded_once = round_money(sum(line_taxes, start=Decimal(0)))
    rounded_per_line = sum((round_money(tax) for tax in line_taxes), start=Decimal(0))
    if amounts_match(invoice.tax_total, rounded_once) or amounts_match(invoice.tax_total, rounded_per_line):
        return []

    return [
        Issue.error(
            "tax_mismatch",
            "tax_total",
            f"tax from line rates is {rounded_once}, the invoice says {invoice.tax_total}",
        )
    ]
