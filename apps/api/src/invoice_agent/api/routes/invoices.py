from typing import Annotated

from fastapi import APIRouter, Query, status

from invoice_agent.api.dependencies import DocumentServiceDep
from invoice_agent.api.errors import ApiError
from invoice_agent.api.schemas import InvoiceListOut
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_agent.storage.pagination import Cursor

router = APIRouter(prefix="/invoices", tags=["invoices"])


@router.get("")
async def list_invoices(
    service: DocumentServiceDep,
    status_filter: Annotated[DocumentStatus | None, Query(alias="status")] = None,
    supplier: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: str | None = None,
) -> InvoiceListOut:
    try:
        decoded = Cursor.decode(cursor) if cursor else None
    except ValueError as error:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "invalid_cursor", str(error)) from error
    page = await service.list_invoices(status=status_filter, supplier=supplier, limit=limit, cursor=decoded)
    return InvoiceListOut.from_page(page)
