from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.money import amounts_match


def check(invoice: Invoice) -> list[Issue]:
    expected = invoice.taxable_amount + invoice.tax_total
    if amounts_match(invoice.total, expected):
        return []
    explained = f"subtotal less the {invoice.discount} discount plus tax" if invoice.discount else "subtotal plus tax"
    return [Issue.error("total_mismatch", "total", f"{explained} is {expected}, the invoice says {invoice.total}")]
