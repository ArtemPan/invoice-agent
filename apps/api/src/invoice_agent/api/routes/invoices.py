from typing import Annotated

from fastapi import APIRouter, Query

from invoice_agent.api.dependencies import DocumentServiceDep
from invoice_agent.api.paging import decode_cursor
from invoice_agent.api.schemas import InvoiceListOut
from invoice_agent.invoices.statuses import DocumentStatus

router = APIRouter(prefix="/invoices", tags=["invoices"])


@router.get("")
async def list_invoices(
    service: DocumentServiceDep,
    status_filter: Annotated[DocumentStatus | None, Query(alias="status")] = None,
    supplier: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: str | None = None,
) -> InvoiceListOut:
    page = await service.list_invoices(
        status=status_filter, supplier=supplier, limit=limit, cursor=decode_cursor(cursor)
    )
    return InvoiceListOut.from_page(page)
