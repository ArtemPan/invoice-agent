from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.money import amounts_match


def check(invoice: Invoice) -> list[Issue]:
    expected = invoice.subtotal + invoice.tax_total
    if amounts_match(invoice.total, expected):
        return []
    return [
        Issue.error(
            "total_mismatch",
            "total",
            f"subtotal plus tax is {expected}, the invoice says {invoice.total}",
        )
    ]
