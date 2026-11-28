from decimal import Decimal

from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.money import amounts_match


def check(invoice: Invoice) -> list[Issue]:
    expected = sum((line.amount for line in invoice.line_items), start=Decimal(0))
    if amounts_match(invoice.subtotal, expected):
        return []
    return [
        Issue.error(
            "subtotal_mismatch",
            "subtotal",
            f"line amounts add up to {expected}, the invoice says {invoice.subtotal}",
        )
    ]
