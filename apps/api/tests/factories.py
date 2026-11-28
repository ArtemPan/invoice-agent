import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.accounts.users import CLI_USER_ID, User, UserKind
from invoice_agent.extraction.schema import ExtractedInvoice, ExtractedLineItem, ExtractedParty, ReadPayload
from invoice_agent.invoices.models import Currency, Invoice, LineItem, Party
from invoice_agent.invoices.statuses import DocumentKind
from invoice_agent.storage.users import UserRepository


def make_line_item(**overrides: Any) -> LineItem:
    fields: dict[str, Any] = {
        "description": "Standing desk",
        "quantity": Decimal("2"),
        "unit_price": Decimal("450.00"),
        "amount": Decimal("900.00"),
        "tax_rate": Decimal("20"),
    }
    return LineItem(**(fields | overrides))


def make_invoice(**overrides: Any) -> Invoice:
    fields: dict[str, Any] = {
        "invoice_number": "INV-1042",
        "issue_date": date(2026, 11, 3),
        "due_date": date(2026, 12, 3),
        "currency": Currency.GBP,
        "supplier": Party(name="Northwind Office Supply Ltd", tax_id="GB123456789"),
        "customer": Party(name="Harbour Analytics Ltd"),
        "line_items": (
            make_line_item(),
            make_line_item(
                description="Monitor arm",
                quantity=Decimal("4"),
                unit_price=Decimal("75.00"),
                amount=Decimal("300.00"),
            ),
        ),
        "subtotal": Decimal("1200.00"),
        "tax_total": Decimal("240.00"),
        "total": Decimal("1440.00"),
    }
    return Invoice(**(fields | overrides))


def make_extracted_invoice(**overrides: Any) -> ExtractedInvoice:
    fields: dict[str, Any] = {
        "invoice_number": "INV-1042",
        "issue_date": "2026-11-03",
        "due_date": "2026-12-03",
        "currency": "GBP",
        "supplier": ExtractedParty(name="Northwind Office Supply Ltd", tax_id="GB123456789"),
        "customer": ExtractedParty(name="Harbour Analytics Ltd"),
        "line_items": [
            ExtractedLineItem(
                description="Standing desk", quantity="2", unit_price="450.00", amount="900.00", tax_rate="20"
            ),
            ExtractedLineItem(
                description="Monitor arm", quantity="4", unit_price="75.00", amount="300.00", tax_rate="20%"
            ),
        ],
        "subtotal": "1,200.00",
        "tax_total": "£240.00",
        "total": "1440.00",
    }
    return ExtractedInvoice.model_validate(fields | overrides)


def invoice_payload(**overrides: Any) -> ReadPayload:
    return ReadPayload(kind=DocumentKind.INVOICE, invoice=make_extracted_invoice(**overrides))


async def add_user(session: AsyncSession, kind: UserKind = UserKind.MEMBER) -> User:
    users = UserRepository(session)
    match kind:
        case UserKind.GUEST:
            return await users.add_guest(datetime.now(UTC) + timedelta(days=7))
        case UserKind.MEMBER:
            return await users.add_member(f"{uuid.uuid4().hex[:12]}@example.com", "not a real hash")
        case UserKind.SYSTEM:
            cli = await users.get(CLI_USER_ID)
            assert cli is not None
            return cli
