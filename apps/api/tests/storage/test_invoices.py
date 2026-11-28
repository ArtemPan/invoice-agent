from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.extraction.pipeline import PipelineResult
from invoice_agent.invoices.models import Party
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_agent.llm.reader import TokenUsage
from invoice_agent.storage.documents import DocumentRepository
from invoice_agent.storage.invoices import InvoiceRepository
from invoice_agent.storage.pagination import Cursor
from invoice_agent.storage.tables import DocumentRow
from tests.factories import make_invoice

SUPPLIERS = [
    ("northwind", "Northwind Office Supply Ltd", DocumentStatus.VALID),
    ("brightline", "Brightline Print Co.", DocumentStatus.NEEDS_REVIEW),
    ("harbour", "Harbour 100% Recycled Paper", DocumentStatus.VALID),
]


@pytest.fixture
async def invoices(session: AsyncSession) -> InvoiceRepository:
    documents = DocumentRepository(session)
    for age, (key, supplier, status) in enumerate(SUPPLIERS):
        record = await documents.add(filename=f"{key}.pdf", sha256=key.ljust(64, "0"), size_bytes=1, storage_key=key)
        invoice = make_invoice(invoice_number=key.upper(), supplier=Party(name=supplier))
        await documents.save_result(
            record.id,
            PipelineResult(
                status=status,
                attempts=1,
                usage=TokenUsage(),
                issues=(),
                invoice=invoice,
                payload=None,
                model_version=None,
                error=None,
            ),
        )
        await session.execute(
            update(DocumentRow)
            .where(DocumentRow.id == record.id)
            .values(created_at=datetime.now(UTC) - timedelta(minutes=age))
        )
    return InvoiceRepository(session)


async def test_lists_newest_invoices_first(invoices: InvoiceRepository) -> None:
    page = await invoices.list()

    assert [item.invoice_number for item in page.items] == ["NORTHWIND", "BRIGHTLINE", "HARBOUR"]
    assert page.next_cursor is None


async def test_filters_by_status_and_supplier(invoices: InvoiceRepository) -> None:
    valid = await invoices.list(status=DocumentStatus.VALID)
    by_supplier = await invoices.list(supplier="print")
    with_wildcard_text = await invoices.list(supplier="100%")

    assert [item.invoice_number for item in valid.items] == ["NORTHWIND", "HARBOUR"]
    assert [item.invoice_number for item in by_supplier.items] == ["BRIGHTLINE"]
    assert [item.invoice_number for item in with_wildcard_text.items] == ["HARBOUR"]


async def test_pages_through_results_with_a_cursor(invoices: InvoiceRepository) -> None:
    first = await invoices.list(limit=2)
    assert first.next_cursor is not None

    second = await invoices.list(limit=2, cursor=Cursor.decode(first.next_cursor))

    assert [item.invoice_number for item in first.items] == ["NORTHWIND", "BRIGHTLINE"]
    assert [item.invoice_number for item in second.items] == ["HARBOUR"]
    assert second.next_cursor is None


def test_rejects_a_cursor_that_was_not_issued_by_the_api() -> None:
    with pytest.raises(ValueError, match="invalid cursor"):
        Cursor.decode("not-a-cursor")
