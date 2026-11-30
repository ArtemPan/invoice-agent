import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Query, Response, UploadFile, status

from invoice_agent.api.dependencies import ContainerDep, DocumentServiceDep
from invoice_agent.api.paging import decode_cursor
from invoice_agent.api.schemas import DocumentListOut, DocumentOut, InvoiceIn
from invoice_agent.invoices.statuses import DocumentStatus

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def submit_document(
    file: UploadFile, response: Response, service: DocumentServiceDep, container: ContainerDep
) -> DocumentOut:
    content = await file.read()
    submission = await service.submit(file.filename or "upload.pdf", content)
    if submission.created:
        container.wake_worker()
    else:
        response.status_code = status.HTTP_200_OK
    return DocumentOut.from_record(submission.document)


@router.get("")
async def list_documents(
    service: DocumentServiceDep,
    status_filter: Annotated[DocumentStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: str | None = None,
) -> DocumentListOut:
    page = await service.list_documents(status=status_filter, limit=limit, cursor=decode_cursor(cursor))
    return DocumentListOut.from_page(page)


@router.get("/{document_id}")
async def get_document(document_id: uuid.UUID, service: DocumentServiceDep) -> DocumentOut:
    return DocumentOut.from_record(await service.get(document_id))


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(document_id: uuid.UUID, service: DocumentServiceDep) -> None:
    await service.delete(document_id)


@router.put("/{document_id}/invoice")
async def correct_invoice(document_id: uuid.UUID, invoice: InvoiceIn, service: DocumentServiceDep) -> DocumentOut:
    return DocumentOut.from_record(await service.correct(document_id, invoice.to_invoice()))


@router.post("/{document_id}/approve")
async def approve_document(document_id: uuid.UUID, service: DocumentServiceDep) -> DocumentOut:
    return DocumentOut.from_record(await service.approve(document_id))


@router.get(
    "/{document_id}/file",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}, "description": "The uploaded PDF"}},
)
async def get_document_file(document_id: uuid.UUID, service: DocumentServiceDep) -> Response:
    pdf = await service.load_pdf(document_id)
    return Response(
        pdf.content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(pdf.filename)}",
            "Cache-Control": "private, max-age=3600",
        },
    )
