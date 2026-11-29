import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.accounts.users import User
from invoice_agent.extraction.pipeline import PipelineResult
from invoice_agent.invoices.errors import DocumentNotApprovable, DocumentNotEditable, DocumentNotFound
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.service import DocumentService
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_agent.llm.reader import TokenUsage
from invoice_agent.storage.documents import DocumentRepository
from tests.doubles import MemoryFileStore
from tests.factories import add_user, make_invoice, make_line_item

WRONG_TOTAL = make_invoice(total=Decimal("1400.00"))


def service(session: AsyncSession, owner: User) -> DocumentService:
    return DocumentService(session, MemoryFileStore(), owner, max_upload_bytes=1024)


async def processed(session: AsyncSession, owner: User, invoice: Invoice | None = WRONG_TOTAL) -> uuid.UUID:
    documents = DocumentRepository(session)
    record = await documents.add(
        owner_id=owner.id, filename="inv.pdf", sha256=uuid.uuid4().hex.ljust(64, "0"), size_bytes=10, storage_key="k"
    )
    issues = (Issue.error("total_mismatch", "total", "does not add up"),) if invoice == WRONG_TOTAL else ()
    status = DocumentStatus.NEEDS_REVIEW if issues else DocumentStatus.VALID
    await documents.save_result(
        record.id,
        PipelineResult(
            status=status if invoice else DocumentStatus.REJECTED,
            attempts=1,
            usage=TokenUsage(),
            issues=issues,
            invoice=invoice,
            payload=None,
            model_version=None,
            error=None,
        ),
    )
    return record.id


async def test_a_correction_is_checked_again_and_clears_the_problem(session: AsyncSession, owner: User) -> None:
    document_id = await processed(session, owner)

    corrected = await service(session, owner).correct(document_id, make_invoice())

    assert corrected.status is DocumentStatus.VALID
    assert corrected.issues == ()
    assert corrected.invoice == make_invoice()
    assert corrected.corrected_at is not None


async def test_a_correction_that_still_does_not_add_up_stays_in_review(session: AsyncSession, owner: User) -> None:
    document_id = await processed(session, owner, make_invoice())

    corrected = await service(session, owner).correct(document_id, make_invoice(subtotal=Decimal("1300.00")))

    assert corrected.status is DocumentStatus.NEEDS_REVIEW
    assert {issue.code for issue in corrected.issues} == {"subtotal_mismatch", "total_mismatch"}


async def test_only_documents_with_an_invoice_can_be_corrected(session: AsyncSession, owner: User) -> None:
    rejected = await processed(session, owner, invoice=None)

    with pytest.raises(DocumentNotEditable):
        await service(session, owner).correct(rejected, make_invoice())


async def test_approves_only_an_invoice_that_passes_every_check(session: AsyncSession, owner: User) -> None:
    documents = service(session, owner)
    document_id = await processed(session, owner)

    with pytest.raises(DocumentNotApprovable):
        await documents.approve(document_id)
    await documents.correct(document_id, make_invoice())
    approved = await documents.approve(document_id)

    assert approved.status is DocumentStatus.APPROVED
    assert approved.approved_at is not None
    assert (await documents.approve(document_id)).approved_at == approved.approved_at


async def test_correcting_an_approved_invoice_sends_it_back_to_be_approved(session: AsyncSession, owner: User) -> None:
    documents = service(session, owner)
    document_id = await processed(session, owner, make_invoice())
    await documents.approve(document_id)

    corrected = await documents.correct(document_id, make_invoice(purchase_order="PO-77"))

    assert (corrected.status, corrected.approved_at) == (DocumentStatus.VALID, None)


async def test_nobody_else_can_correct_or_approve(session: AsyncSession, owner: User) -> None:
    document_id = await processed(session, owner, make_invoice())
    stranger = service(session, await add_user(session))

    with pytest.raises(DocumentNotFound):
        await stranger.correct(document_id, make_invoice())
    with pytest.raises(DocumentNotFound):
        await stranger.approve(document_id)


async def test_exports_one_row_per_line_of_the_owners_invoices(session: AsyncSession, owner: User) -> None:
    await processed(
        session, owner, make_invoice(discount=Decimal("120.00"), tax_total=Decimal("216.00"), total=Decimal("1296.00"))
    )
    await processed(session, owner, invoice=None)
    await processed(session, await add_user(session), make_invoice())

    rows = (await service(session, owner).export_csv()).splitlines()

    assert rows[0].startswith("document_id,status,invoice_number,issue_date,due_date,currency,supplier_name")
    assert len(rows) == 3
    assert rows[1].split(",")[10:16] == ["1", "Standing desk", "2", "450.00", "900.00", "20"]
    assert rows[1].endswith("1200.00,120.00,,216.00,1296.00")


async def test_exports_only_the_requested_status(session: AsyncSession, owner: User) -> None:
    documents = service(session, owner)
    approved = await processed(session, owner, make_invoice())
    await documents.approve(approved)
    await processed(session, owner)

    rows = (await documents.export_csv(DocumentStatus.APPROVED)).splitlines()

    assert len(rows) == 3
    assert all(row.split(",")[1] == "approved" for row in rows[1:])


async def test_warnings_from_history_can_be_approved_anyway(session: AsyncSession, owner: User) -> None:
    documents = service(session, owner)
    await processed(session, owner, make_invoice())
    second = await processed(session, owner, make_invoice())

    flagged = await documents.correct(second, make_invoice())
    approved = await documents.approve(second)

    assert flagged.status is DocumentStatus.NEEDS_REVIEW
    assert [issue.code for issue in flagged.issues] == ["possible_duplicate"]
    assert approved.status is DocumentStatus.APPROVED


async def test_deletes_a_document_for_its_owner_only(session: AsyncSession, owner: User) -> None:
    document_id = await processed(session, owner, make_invoice())

    with pytest.raises(DocumentNotFound):
        await service(session, await add_user(session)).delete(document_id)
    await service(session, owner).delete(document_id)

    with pytest.raises(DocumentNotFound):
        await service(session, owner).get(document_id)


async def test_lists_price_changes_across_invoices(session: AsyncSession, owner: User) -> None:
    await processed(session, owner, make_invoice(issue_date=date(2026, 10, 1)))
    raised = make_line_item(unit_price=Decimal("495.00"), amount=Decimal("990.00"))
    await processed(session, owner, make_invoice(invoice_number="INV-2000", line_items=(raised,)))

    [change] = await service(session, owner).price_changes()

    assert (change.description, change.before.unit_price, change.after.unit_price) == (
        "Standing desk",
        Decimal("450.00"),
        Decimal("495.00"),
    )
