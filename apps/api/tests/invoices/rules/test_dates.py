from datetime import date

from invoice_agent.invoices.issues import Severity
from invoice_agent.invoices.rules import dates
from tests.factories import make_invoice

TODAY = date(2026, 11, 28)


def test_accepts_due_date_after_issue_date() -> None:
    assert dates.check(make_invoice(), TODAY) == []


def test_accepts_invoice_without_due_date() -> None:
    assert dates.check(make_invoice(due_date=None), TODAY) == []


def test_reports_due_date_before_issue_date_as_error() -> None:
    [issue] = dates.check(make_invoice(due_date=date(2026, 10, 1)), TODAY)

    assert (issue.code, issue.severity) == ("due_before_issue", Severity.ERROR)


def test_reports_future_issue_date_as_warning() -> None:
    invoice = make_invoice(issue_date=date(2026, 12, 15), due_date=None)

    [issue] = dates.check(invoice, TODAY)

    assert (issue.code, issue.severity) == ("issue_date_in_future", Severity.WARNING)
