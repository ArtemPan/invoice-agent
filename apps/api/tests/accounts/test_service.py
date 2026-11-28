from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.accounts.errors import EmailTaken, InvalidCredentials, TooManyAttempts
from invoice_agent.accounts.service import AccountService
from invoice_agent.accounts.users import SHOWCASE_USER_ID, UserKind
from invoice_agent.invoices.statuses import DocumentOrigin, DocumentStatus
from invoice_agent.storage.documents import DocumentRepository
from tests.doubles import fast_passwords

NOW = datetime(2026, 11, 28, 12, tzinfo=UTC)


class Clock:
    def __init__(self, now: datetime = NOW) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def accounts(session: AsyncSession, clock: Clock | None = None) -> AccountService:
    return AccountService(session, fast_passwords(), clock or Clock())


async def add_showcase_document(session: AsyncSession) -> None:
    documents = DocumentRepository(session)
    record = await documents.add(
        owner_id=SHOWCASE_USER_ID, filename="025.pdf", sha256="s" * 64, size_bytes=10, storage_key="s.pdf"
    )
    await documents.mark_failed(record.id, "shown as an example of a failure")


async def test_a_guest_starts_with_copies_of_the_showcase(session: AsyncSession) -> None:
    await add_showcase_document(session)

    signed_in = await accounts(session).start_guest()

    assert signed_in.user.kind is UserKind.GUEST
    assert signed_in.expires_at == NOW + timedelta(days=7) == signed_in.user.expires_at
    page = await DocumentRepository(session).list(signed_in.user.id)
    assert [(item.filename, item.origin, item.status) for item in page.items] == [
        ("025.pdf", DocumentOrigin.SAMPLE, DocumentStatus.FAILED)
    ]


async def test_a_session_token_identifies_its_user_until_it_expires(session: AsyncSession) -> None:
    clock = Clock()
    service = accounts(session, clock)
    signed_in = await service.start_guest()

    assert await service.authenticate(signed_in.token) == signed_in.user
    assert await service.authenticate("forged-token") is None
    clock.now = NOW + timedelta(days=8)
    assert await service.authenticate(signed_in.token) is None


async def test_registers_a_member_with_a_normalised_email(session: AsyncSession) -> None:
    service = accounts(session)

    signed_in = await service.register("  Ada@Example.COM ", "long enough password")

    assert (signed_in.user.kind, signed_in.user.email) == (UserKind.MEMBER, "ada@example.com")
    assert signed_in.expires_at == NOW + timedelta(days=30)
    assert await service.authenticate(signed_in.token) == signed_in.user


async def test_refuses_a_second_account_for_one_email(session: AsyncSession) -> None:
    service = accounts(session)
    await service.register("ada@example.com", "long enough password")

    with pytest.raises(EmailTaken):
        await service.register("ADA@example.com", "another password")


async def test_a_guest_who_registers_keeps_their_documents_and_gets_a_new_session(session: AsyncSession) -> None:
    await add_showcase_document(session)
    service = accounts(session)
    guest = await service.start_guest()

    member = await service.register("ada@example.com", "long enough password", current=guest.user)

    assert member.user.id == guest.user.id
    assert (member.user.kind, member.user.expires_at) == (UserKind.MEMBER, None)
    assert await service.authenticate(guest.token) is None
    assert len((await DocumentRepository(session).list(member.user.id)).items) == 1


async def test_signs_in_with_the_right_password_only(session: AsyncSession) -> None:
    service = accounts(session)
    registered = await service.register("ada@example.com", "long enough password")

    signed_in = await service.sign_in("Ada@example.com", "long enough password")

    assert signed_in.user == registered.user
    assert signed_in.token != registered.token
    with pytest.raises(InvalidCredentials):
        await service.sign_in("ada@example.com", "wrong password")
    with pytest.raises(InvalidCredentials):
        await service.sign_in("nobody@example.com", "long enough password")


async def test_locks_an_email_after_ten_failed_sign_ins(session: AsyncSession) -> None:
    clock = Clock()
    service = accounts(session, clock)
    await service.register("ada@example.com", "long enough password")
    for _ in range(10):
        with pytest.raises(InvalidCredentials):
            await service.sign_in("ada@example.com", "guess")

    with pytest.raises(TooManyAttempts, match="15 minutes"):
        await service.sign_in("ada@example.com", "long enough password")

    clock.now = NOW + timedelta(minutes=16)
    assert (await service.sign_in("ada@example.com", "long enough password")).user.email == "ada@example.com"


async def test_signing_out_ends_the_session(session: AsyncSession) -> None:
    service = accounts(session)
    signed_in = await service.register("ada@example.com", "long enough password")

    await service.sign_out(signed_in.token)

    assert await service.authenticate(signed_in.token) is None
