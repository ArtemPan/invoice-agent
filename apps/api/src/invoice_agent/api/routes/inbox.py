from fastapi import APIRouter

from invoice_agent.api.dependencies import ContainerDep, CurrentUserDep, SessionDep
from invoice_agent.api.schemas import InboxMessageOut, InboxOut
from invoice_agent.mail.addresses import inbox_address
from invoice_agent.storage.inbox import InboxRepository
from invoice_agent.storage.users import UserRepository

router = APIRouter(prefix="/inbox", tags=["inbox"])


async def describe_inbox(container: ContainerDep, session: SessionDep, user: CurrentUserDep) -> InboxOut:
    address = container.settings.mailbox_address
    if container.mail is None or address is None:
        return InboxOut(enabled=False, address=None, checked_at=None, messages=[])
    token = await UserRepository(session).inbox_token(user.id)
    await session.commit()
    entries = await InboxRepository(session).recent(user.id)
    return InboxOut(
        enabled=True,
        address=inbox_address(address, token),
        checked_at=container.mail.checked_at,
        messages=[InboxMessageOut.from_entry(entry) for entry in entries],
    )


@router.get("")
async def get_inbox(container: ContainerDep, session: SessionDep, user: CurrentUserDep) -> InboxOut:
    return await describe_inbox(container, session, user)


@router.post("/check")
async def check_inbox(container: ContainerDep, session: SessionDep, user: CurrentUserDep) -> InboxOut:
    if container.mail is not None:
        await container.mail.check_soon()
    return await describe_inbox(container, session, user)
