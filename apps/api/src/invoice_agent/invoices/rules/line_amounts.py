from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.money import amounts_match, round_money


def check(invoice: Invoice) -> list[Issue]:
    issues: list[Issue] = []
    for index, line in enumerate(invoice.line_items):
        expected = round_money(line.quantity * line.unit_price)
        if not amounts_match(line.amount, expected):
            issues.append(
                Issue.error(
                    "line_amount_mismatch",
                    f"line_items[{index}].amount",
                    f"{line.quantity} × {line.unit_price} is {expected}, the invoice says {line.amount}",
                )
            )
    return issues
