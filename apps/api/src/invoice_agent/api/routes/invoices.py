from typing import Annotated

from fastapi import APIRouter, Query, Response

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


@router.get(
    "/export.csv",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}, "description": "One row per invoice line"}},
)
async def export_invoices(
    service: DocumentServiceDep,
    status_filter: Annotated[DocumentStatus | None, Query(alias="status")] = None,
) -> Response:
    return Response(
        await service.export_csv(status_filter),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="invoices.csv"'},
    )
