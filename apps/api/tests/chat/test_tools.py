import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from invoice_agent.chat.model import Json
from invoice_agent.chat.tools import TOOLS_BY_NAME
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Currency, Invoice, Party
from invoice_agent.invoices.records import DocumentRecord
from invoice_agent.invoices.statuses import DocumentOrigin, DocumentStatus
from tests.factories import make_invoice, make_line_item


def record(invoice: Invoice, status: DocumentStatus = DocumentStatus.VALID, *issues: Issue) -> DocumentRecord:
    return DocumentRecord(
        id=uuid.uuid4(),
        owner_id=uuid.uuid4(),
        filename="inv.pdf",
        sha256="0" * 64,
        size_bytes=1,
        storage_key="k",
        status=status,
        origin=DocumentOrigin.UPLOAD,
        attempts=1,
        created_at=datetime(2026, 11, 20, tzinfo=UTC),
        issues=issues,
        invoice=invoice,
    )


NORTHWIND = Party(name="Northwind Office Supply Ltd")
HARBOUR = Party(name="Harbour Print Co")
RECORDS = [
    record(
        make_invoice(invoice_number="N-1", supplier=NORTHWIND, issue_date=date(2026, 10, 5), total=Decimal("100.10"))
    ),
    record(
        make_invoice(invoice_number="N-2", supplier=NORTHWIND, issue_date=date(2026, 11, 5), total=Decimal("200.20"))
    ),
    record(
        make_invoice(
            invoice_number="H-1",
            supplier=HARBOUR,
            issue_date=date(2026, 11, 9),
            currency=Currency.EUR,
            total=Decimal("50.00"),
        ),
        DocumentStatus.NEEDS_REVIEW,
        Issue.error("total_mismatch", "total", "subtotal plus tax is 60.00, the invoice says 50.00"),
    ),
]


def call(name: str, **arguments: object) -> Json:
    return TOOLS_BY_NAME[name].call(RECORDS, arguments).result


def test_searches_by_supplier_period_and_status() -> None:
    november = call("search_invoices", supplier="northwind", issued_from="2026-11-01", issued_to="2026-11-30")
    waiting = call("search_invoices", status="needs_review")

    assert [invoice["invoice_number"] for invoice in november["invoices"]] == ["N-2"]
    assert [invoice["invoice_number"] for invoice in waiting["invoices"]] == ["H-1"]
    assert waiting["invoices"][0]["problems"] == ["total_mismatch"]


def test_adds_up_spending_exactly_and_never_across_currencies() -> None:
    result = call("spending_by_supplier")

    assert result["suppliers"] == [
        {
            "supplier": "Northwind Office Supply Ltd",
            "currency": "GBP",
            "invoices": 2,
            "total": "300.30",
            "tax": "480.00",
            "awaiting_review": 0,
        },
        {
            "supplier": "Harbour Print Co",
            "currency": "EUR",
            "invoices": 1,
            "total": "50.00",
            "tax": "240.00",
            "awaiting_review": 1,
        },
    ]
    assert result["total_by_currency"] == {"GBP": "300.30", "EUR": "50.00"}


def test_lists_price_changes_and_points_at_the_newer_invoice() -> None:
    cheaper = make_line_item(unit_price=Decimal("400.00"), amount=Decimal("800.00"))
    records = [
        *RECORDS[:1],
        record(
            make_invoice(invoice_number="N-3", supplier=NORTHWIND, issue_date=date(2026, 11, 20), line_items=(cheaper,))
        ),
    ]

    output = TOOLS_BY_NAME["price_changes"].call(records, {"only_increases": False})

    [change] = output.result["changes"]
    assert (change["item"], change["before"], change["now"], change["change_percent"]) == (
        "Standing desk",
        "450",
        "400",
        "-11.1",
    )
    assert [document.label for document in output.documents] == ["N-3 · Northwind Office Supply Ltd"]
    assert TOOLS_BY_NAME["price_changes"].call(records, {"only_increases": True}).result == {"changes": []}


def test_opens_one_invoice_by_its_number_or_says_it_is_missing() -> None:
    details = call("invoice_details", invoice_number="n 2")
    missing = call("invoice_details", invoice_number="X-9")

    assert (details["invoice_number"], len(details["lines"]), details["lines"][0]["quantity"]) == ("N-2", 2, "2")
    assert missing == {"error": "no invoice numbered X-9"}


def test_lists_what_needs_attention_with_the_reasons() -> None:
    result = call("needs_attention")

    assert result["count"] == 1
    assert result["invoices"][0]["problems"] == ["subtotal plus tax is 60.00, the invoice says 50.00"]
