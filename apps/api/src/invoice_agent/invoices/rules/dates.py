from datetime import date

from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice


def check(invoice: Invoice, today: date) -> list[Issue]:
    issues: list[Issue] = []
    if invoice.due_date is not None and invoice.due_date < invoice.issue_date:
        issues.append(
            Issue.error(
                "due_before_issue",
                "due_date",
                f"due date {invoice.due_date} is before the issue date {invoice.issue_date}",
            )
        )
    if invoice.issue_date > today:
        issues.append(
            Issue.warning(
                "issue_date_in_future",
                "issue_date",
                f"issue date {invoice.issue_date} is after today, {today}",
            )
        )
    return issues
