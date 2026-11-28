from collections.abc import Callable
from datetime import date

from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.rules import dates, line_amounts, subtotal, tax, total

type Rule = Callable[[Invoice], list[Issue]]

ARITHMETIC_RULES: tuple[Rule, ...] = (
    line_amounts.check,
    subtotal.check,
    tax.check,
    total.check,
)


def validate(invoice: Invoice, today: date) -> list[Issue]:
    issues = [issue for rule in ARITHMETIC_RULES for issue in rule(invoice)]
    return issues + dates.check(invoice, today)
