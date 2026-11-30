from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Cookie, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.accounts.errors import NotAuthenticated
from invoice_agent.accounts.service import AccountService
from invoice_agent.accounts.users import User
from invoice_agent.api.container import Container
from invoice_agent.api.cookies import SESSION_COOKIE
from invoice_agent.chat.agent import ChatAgent
from invoice_agent.chat.service import ChatService
from invoice_agent.config import Settings
from invoice_agent.invoices.service import DocumentService


def get_container(request: Request) -> Container:
    return request.app.state.container


def get_settings(container: Annotated[Container, Depends(get_container)]) -> Settings:
    return container.settings


async def get_session(container: Annotated[Container, Depends(get_container)]) -> AsyncIterator[AsyncSession]:
    async with container.sessions() as session:
        yield session


def get_account_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    container: Annotated[Container, Depends(get_container)],
) -> AccountService:
    return AccountService(session, container.passwords)


async def get_optional_user(
    accounts: Annotated[AccountService, Depends(get_account_service)],
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE, include_in_schema=False)] = None,
) -> User | None:
    return await accounts.authenticate(token) if token else None


def get_current_user(user: Annotated[User | None, Depends(get_optional_user)]) -> User:
    if user is None:
        raise NotAuthenticated()
    return user


def get_document_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    container: Annotated[Container, Depends(get_container)],
    user: Annotated[User, Depends(get_current_user)],
) -> DocumentService:
    settings = container.settings
    return DocumentService(
        session,
        container.files,
        user,
        max_upload_bytes=settings.max_upload_bytes,
        limits=settings.upload_limits,
    )


ContainerDep = Annotated[Container, Depends(get_container)]


def get_chat_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    container: Annotated[Container, Depends(get_container)],
    user: Annotated[User, Depends(get_current_user)],
) -> ChatService:
    return ChatService(session, ChatAgent(container.chat), user, container.settings.chat_limits)


SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]
AccountServiceDep = Annotated[AccountService, Depends(get_account_service)]
OptionalUserDep = Annotated[User | None, Depends(get_optional_user)]
CurrentUserDep = Annotated[User, Depends(get_current_user)]
DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]
ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]
