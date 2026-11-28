from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.invoices.records import InvoiceSummary
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_agent.storage.mappers import summary_from_rows
from invoice_agent.storage.pagination import Cursor, Page
from invoice_agent.storage.tables import DocumentRow, InvoiceRow


class InvoiceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(
        self,
        *,
        status: DocumentStatus | None = None,
        supplier: str | None = None,
        limit: int = 50,
        cursor: Cursor | None = None,
    ) -> Page[InvoiceSummary]:
        query = (
            select(DocumentRow, InvoiceRow)
            .join(InvoiceRow, InvoiceRow.document_id == DocumentRow.id)
            .order_by(DocumentRow.created_at.desc(), DocumentRow.id.desc())
            .limit(limit + 1)
        )
        if status is not None:
            query = query.where(DocumentRow.status == status)
        if supplier:
            query = query.where(InvoiceRow.supplier_name.icontains(supplier, autoescape=True))
        if cursor is not None:
            query = query.where(
                tuple_(DocumentRow.created_at, DocumentRow.id) < (cursor.created_at, cursor.document_id)
            )

        rows = (await self._session.execute(query)).all()
        summaries = tuple(summary_from_rows(document, invoice) for document, invoice in rows[:limit])
        has_more = len(rows) > limit
        next_cursor = Cursor(summaries[-1].created_at, summaries[-1].document_id).encode() if has_more else None
        return Page(items=summaries, next_cursor=next_cursor)
