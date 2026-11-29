from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.accounts.service import AccountService
from invoice_agent.maintenance.housekeeping import Cleanup, Housekeeping
from invoice_agent.storage.files import StoredFileRepository
from invoice_agent.storage.logins import FailedLoginRepository
from invoice_agent.storage.tables import UserRow
from tests.doubles import fast_passwords


async def test_removes_expired_guests_sessions_attempts_and_unused_files(
    committed_sessions: async_sessionmaker[AsyncSession],
) -> None:
    now = datetime.now(UTC)
    async with committed_sessions() as session:
        accounts = AccountService(session, fast_passwords(), lambda: now - timedelta(days=8))
        await accounts.start_guest()
        member = await AccountService(session, fast_passwords(), lambda: now).register("ada@example.com", "password1")
        await FailedLoginRepository(session).add("ada@example.com", now - timedelta(days=2))
        await StoredFileRepository(session).save("orphan.pdf", b"%PDF-")
        await session.commit()

    cleanup = await Housekeeping(committed_sessions, lambda: now + timedelta(hours=2)).run()

    assert cleanup == Cleanup(guests=1, sessions=0, failed_logins=1, files=1, inbox_messages=0)
    async with committed_sessions() as session:
        remaining = await session.scalar(select(func.count()).select_from(UserRow).where(UserRow.kind != "system"))
        assert remaining == 1
        assert await AccountService(session, fast_passwords()).authenticate(member.token) is not None
