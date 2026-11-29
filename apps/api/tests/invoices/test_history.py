import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from invoice_agent.invoices.history import duplicate_issues, history_issues, price_changes, price_issues
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Currency, Invoice, Party
from invoice_agent.invoices.records import DocumentRecord
from invoice_agent.invoices.statuses import DocumentOrigin, DocumentStatus
from tests.factories import make_invoice, make_line_item

NOVEMBER = date(2026, 11, 3)
OCTOBER = date(2026, 10, 6)
WARNING = Issue.warning("price_increase", "line_items[0].unit_price", "up")
ERROR = Issue.error("total_mismatch", "total", "does not add up")


def record(
    invoice: Invoice,
    status: DocumentStatus = DocumentStatus.VALID,
    filename: str = "old.pdf",
    issues: tuple[Issue, ...] = (),
) -> DocumentRecord:
    return DocumentRecord(
        id=uuid.uuid4(),
        owner_id=uuid.uuid4(),
        filename=filename,
        sha256="0" * 64,
        size_bytes=1,
        storage_key="k",
        status=status,
        origin=DocumentOrigin.UPLOAD,
        attempts=1,
        created_at=datetime(2026, 11, 4, 9, tzinfo=UTC),
        issues=issues,
        invoice=invoice,
    )


def priced(
    price: str, *, issued: date = OCTOBER, number: str = "INV-0900", currency: Currency = Currency.GBP
) -> Invoice:
    line = make_line_item(unit_price=Decimal(price), amount=Decimal(price) * 2)
    return make_invoice(invoice_number=number, issue_date=issued, currency=currency, line_items=(line,))


def test_finds_the_same_invoice_received_before() -> None:
    earlier = record(make_invoice(invoice_number="inv 1042"), filename="scan.pdf")

    [issue] = duplicate_issues(make_invoice(invoice_number="INV-1042"), [earlier])

    assert (issue.code, issue.severity, issue.field) == ("possible_duplicate", "warning", "invoice_number")
    assert (
        issue.message
        == "invoice INV-1042 from Northwind Office Supply Ltd was already received on 4 Nov 2026 as scan.pdf"
    )


def test_tells_suppliers_apart_by_tax_id_or_name() -> None:
    other_supplier = record(make_invoice(supplier=Party(name="Northwind Office Supply Ltd", tax_id="GB999")))
    renamed_same_supplier = record(make_invoice(supplier=Party(name="Northwind Ltd", tax_id="GB 123 456 789")))
    no_tax_ids = record(make_invoice(supplier=Party(name="NORTHWIND office supply ltd.")))

    assert duplicate_issues(make_invoice(), [other_supplier]) == []
    assert len(duplicate_issues(make_invoice(), [renamed_same_supplier])) == 1
    assert len(duplicate_issues(make_invoice(supplier=Party(name="Northwind Office Supply Ltd")), [no_tax_ids])) == 1


def test_warns_when_a_price_goes_up_by_five_percent_or_more() -> None:
    history = [record(priced("400.00"))]

    [issue] = price_issues(priced("440.00", issued=NOVEMBER, number="INV-1000"), history)

    assert (issue.code, issue.field) == ("price_increase", "line_items[0].unit_price")
    assert issue.message == "Standing desk cost 400 on invoice INV-0900 of 6 Oct 2026, now 440, up 10.0%"
    assert price_issues(priced("419.99", issued=NOVEMBER), history) == []
    assert price_issues(priced("350.00", issued=NOVEMBER), history) == []


def test_compares_with_the_latest_earlier_trusted_invoice_in_the_same_currency() -> None:
    history = [
        record(priced("300.00", issued=date(2026, 9, 1))),
        record(priced("400.00")),
        record(priced("100.00", issued=date(2026, 10, 20)), status=DocumentStatus.NEEDS_REVIEW, issues=(ERROR,)),
        record(priced("100.00", issued=date(2026, 10, 21), currency=Currency.EUR)),
        record(priced("100.00", issued=date(2026, 12, 1))),
    ]

    [issue] = price_issues(priced("440.00", issued=NOVEMBER), history)

    assert "cost 400 on invoice INV-0900" in issue.message


def test_combines_duplicate_and_price_warnings() -> None:
    history = [record(priced("400.00", number="INV-1000"))]

    codes = [issue.code for issue in history_issues(priced("440.00", issued=NOVEMBER, number="INV-1000"), history)]

    assert codes == ["possible_duplicate", "price_increase"]


def test_lists_every_price_change_newest_first() -> None:
    records = [
        record(priced("400.00")),
        record(priced("440.00", issued=NOVEMBER, number="INV-1000")),
        record(priced("420.00", issued=date(2026, 11, 20), number="INV-1100")),
        record(priced("999.00", issued=date(2026, 11, 25), number="INV-1200"), status=DocumentStatus.REJECTED),
    ]

    changes = price_changes(records)

    assert [(change.before.unit_price, change.after.unit_price) for change in changes] == [
        (Decimal("440.00"), Decimal("420.00")),
        (Decimal("400.00"), Decimal("440.00")),
    ]
    assert changes[1].share == Decimal("0.1")


def test_trusts_invoices_whose_only_problems_are_warnings() -> None:
    flagged = record(priced("400.00"), status=DocumentStatus.NEEDS_REVIEW, issues=(WARNING,))
    broken = record(priced("300.00", issued=date(2026, 10, 10)), status=DocumentStatus.NEEDS_REVIEW, issues=(ERROR,))

    [issue] = price_issues(priced("440.00", issued=NOVEMBER), [flagged, broken])

    assert "cost 400" in issue.message


def test_ignores_one_item_listed_twice_on_the_same_invoice() -> None:
    lines = (
        make_line_item(description="Coffee", unit_price=Decimal("8.49"), amount=Decimal("16.98")),
        make_line_item(description="Coffee", unit_price=Decimal("7.27"), amount=Decimal("14.54")),
    )

    assert price_changes([record(make_invoice(line_items=lines))]) == []
