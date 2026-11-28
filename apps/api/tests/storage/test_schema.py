import uuid
from decimal import Decimal

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Connection, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from sqlalchemy.orm import selectinload

from invoice_agent.accounts.users import CLI_USER_ID, User
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_agent.storage.tables import Base, DocumentRow, InvoiceRow, LineItemRow
from tests.factories import make_invoice


def document_row(sha256: str = "a" * 64, owner_id: uuid.UUID = CLI_USER_ID) -> DocumentRow:
    return DocumentRow(
        owner_id=owner_id,
        filename="inv-1042.pdf",
        sha256=sha256,
        size_bytes=48_000,
        storage_key=f"{sha256}.pdf",
        status=DocumentStatus.QUEUED,
    )


def schema_differences(connection: Connection) -> list[object]:
    return list(compare_metadata(MigrationContext.configure(connection), Base.metadata))


async def test_migrations_match_the_table_definitions(engine: AsyncEngine) -> None:
    async with engine.connect() as connection:
        assert await connection.run_sync(schema_differences) == []


async def test_stores_money_without_losing_cents(session: AsyncSession) -> None:
    invoice = make_invoice()
    document = document_row()
    document.invoice = InvoiceRow(
        invoice_number=invoice.invoice_number,
        issue_date=invoice.issue_date,
        currency=invoice.currency,
        supplier_name=invoice.supplier.name,
        customer_name=invoice.customer.name,
        subtotal=Decimal("1200.10"),
        tax_total=Decimal("240.02"),
        total=Decimal("1440.12"),
        line_items=[
            LineItemRow(
                position=0,
                description="Flyers",
                quantity=Decimal("2000"),
                unit_price=Decimal("0.1235"),
                amount=Decimal("247.00"),
            )
        ],
    )
    session.add(document)
    await session.flush()
    session.expunge_all()

    stored = await session.scalar(
        select(InvoiceRow).where(InvoiceRow.document_id == document.id).options(selectinload(InvoiceRow.line_items))
    )

    assert stored is not None
    assert stored.total == Decimal("1440.12")
    assert stored.line_items[0].unit_price == Decimal("0.1235")


async def test_lets_different_owners_keep_the_same_file(session: AsyncSession, owner: User) -> None:
    session.add(document_row(sha256="c" * 64))
    session.add(document_row(sha256="c" * 64, owner_id=owner.id))

    await session.flush()


async def test_refuses_the_same_file_twice_for_one_owner(session: AsyncSession) -> None:
    session.add(document_row(sha256="b" * 64))
    await session.flush()

    session.add(document_row(sha256="b" * 64))
    with pytest.raises(IntegrityError):
        await session.flush()
