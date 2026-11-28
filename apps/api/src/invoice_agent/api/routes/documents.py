import uuid

from fastapi import APIRouter, Response, UploadFile, status

from invoice_agent.api.dependencies import DocumentServiceDep
from invoice_agent.api.schemas import DocumentOut

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def submit_document(file: UploadFile, response: Response, service: DocumentServiceDep) -> DocumentOut:
    content = await file.read()
    submission = await service.submit(file.filename or "upload.pdf", content)
    if not submission.created:
        response.status_code = status.HTTP_200_OK
    return DocumentOut.from_record(submission.document)


@router.get("/{document_id}")
async def get_document(document_id: uuid.UUID, service: DocumentServiceDep) -> DocumentOut:
    return DocumentOut.from_record(await service.get(document_id))
