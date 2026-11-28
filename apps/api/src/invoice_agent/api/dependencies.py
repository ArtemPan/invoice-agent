from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.api.container import Container
from invoice_agent.invoices.service import DocumentService


def get_container(request: Request) -> Container:
    return request.app.state.container


async def get_session(container: Annotated[Container, Depends(get_container)]) -> AsyncIterator[AsyncSession]:
    async with container.sessions() as session:
        yield session


def get_document_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    container: Annotated[Container, Depends(get_container)],
) -> DocumentService:
    return DocumentService(session, container.files, max_upload_bytes=container.settings.max_upload_bytes)


SessionDep = Annotated[AsyncSession, Depends(get_session)]
DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]
