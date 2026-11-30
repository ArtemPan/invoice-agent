import asyncio
import logging
import time
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.accounts.users import User
from invoice_agent.clock import utc_now
from invoice_agent.invoices.errors import DocumentError
from invoice_agent.invoices.limits import UploadLimits
from invoice_agent.invoices.service import DocumentService
from invoice_agent.invoices.statuses import DocumentOrigin
from invoice_agent.mail.addresses import tokens_for
from invoice_agent.mail.mailbox import Mailbox, RawMail
from invoice_agent.mail.messages import IncomingMail, parse_mail
from invoice_agent.storage.files import FileStore
from invoice_agent.storage.inbox import InboxRepository
from invoice_agent.storage.users import UserRepository

log = logging.getLogger(__name__)

BATCH = 50
MIN_SECONDS_BETWEEN_CHECKS = 15.0
UNCLAIMED_GRACE = timedelta(days=1)


def describe(queued: int, problems: list[str], attachments: int) -> str:
    if attachments == 0:
        return "no PDF attachment was found"
    parts = [f"{queued} {'PDF' if queued == 1 else 'PDFs'} queued"] if queued else []
    return "; ".join(parts + problems)


class MailIngest:
    def __init__(
        self,
        mailbox: Mailbox,
        sessions: async_sessionmaker[AsyncSession],
        files: FileStore,
        *,
        address: str,
        max_upload_bytes: int,
        limits: UploadLimits,
        clock: Callable[[], datetime] = utc_now,
        on_queued: Callable[[], None] | None = None,
    ) -> None:
        self._mailbox = mailbox
        self._sessions = sessions
        self._files = files
        self._address = address
        self._max_upload_bytes = max_upload_bytes
        self._limits = limits
        self._clock = clock
        self._on_queued = on_queued
        self._lock = asyncio.Lock()
        self._last_check = float("-inf")
        self.checked_at: datetime | None = None

    async def check_soon(self) -> None:
        if time.monotonic() - self._last_check >= MIN_SECONDS_BETWEEN_CHECKS:
            await self.run()

    async def close(self) -> None:
        await self._mailbox.close()

    async def run(self) -> int:
        async with self._lock:
            self._last_check = time.monotonic()
            mails = await self._mailbox.collect(BATCH)
            finished: list[RawMail] = []
            for mail in mails:
                try:
                    taken = await self._take(mail)
                except Exception:
                    log.exception("could not take mail %s", mail.uid)
                    taken = False
                if taken or self._unclaimed_for_long(mail):
                    finished.append(mail)
            await self._mailbox.discard(finished)
            self.checked_at = self._clock()
            return len(finished)

    def _unclaimed_for_long(self, mail: RawMail) -> bool:
        arrived = mail.received_at or parse_mail(mail.content).sent_at
        return arrived is not None and self._clock() - arrived > UNCLAIMED_GRACE

    async def _take(self, raw: RawMail) -> bool:
        mail = parse_mail(raw.content)
        async with self._sessions() as session:
            owner = await self._owner(session, mail)
            if owner is None:
                log.info("left mail %s for whichever environment knows its address", raw.uid)
                return False
            documents = DocumentService(
                session, self._files, owner, max_upload_bytes=self._max_upload_bytes, limits=self._limits
            )
            queued = 0
            problems: list[str] = []
            for attachment in mail.attachments:
                try:
                    submission = await documents.submit(attachment.filename, attachment.content, DocumentOrigin.EMAIL)
                except DocumentError as error:
                    problems.append(f"{attachment.filename}: {error}")
                    continue
                if submission.created:
                    queued += 1
                else:
                    problems.append(f"{attachment.filename} was already uploaded")
            await InboxRepository(session).add(
                owner.id,
                sender=mail.sender,
                subject=mail.subject,
                queued=queued,
                outcome=describe(queued, problems, len(mail.attachments)),
            )
            await session.commit()
            if queued and self._on_queued is not None:
                self._on_queued()
            return True

    async def _owner(self, session: AsyncSession, mail: IncomingMail) -> User | None:
        users = UserRepository(session)
        for token in tokens_for(self._address, mail.recipients):
            owner = await users.find_by_inbox_token(token)
            if owner is not None:
                return owner
        return None
