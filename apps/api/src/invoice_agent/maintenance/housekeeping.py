import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.clock import utc_now
from invoice_agent.storage.files import StoredFileRepository
from invoice_agent.storage.inbox import InboxRepository
from invoice_agent.storage.logins import FailedLoginRepository
from invoice_agent.storage.sessions import SessionRepository
from invoice_agent.storage.users import UserRepository

log = logging.getLogger(__name__)

FAILED_LOGIN_RETENTION = timedelta(days=1)
ORPHAN_FILE_GRACE = timedelta(hours=1)
INBOX_RETENTION = timedelta(days=30)


@dataclass(frozen=True)
class Cleanup:
    guests: int
    sessions: int
    failed_logins: int
    files: int
    inbox_messages: int


class Housekeeping:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], clock: Callable[[], datetime] = utc_now) -> None:
        self._sessions = sessions
        self._clock = clock

    async def run(self) -> Cleanup:
        now = self._clock()
        async with self._sessions.begin() as session:
            cleanup = Cleanup(
                guests=await UserRepository(session).delete_expired_guests(now),
                sessions=await SessionRepository(session).delete_expired(now),
                failed_logins=await FailedLoginRepository(session).delete_before(now - FAILED_LOGIN_RETENTION),
                files=await StoredFileRepository(session).delete_orphans(now - ORPHAN_FILE_GRACE),
                inbox_messages=await InboxRepository(session).delete_before(now - INBOX_RETENTION),
            )
        log.info("housekeeping removed %s", cleanup)
        return cleanup
