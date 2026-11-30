from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.accounts.users import User, UserKind
from invoice_agent.invoices.limits import UploadLimits
from invoice_agent.invoices.statuses import DocumentOrigin, DocumentStatus
from invoice_agent.mail.addresses import inbox_address
from invoice_agent.mail.ingest import MailIngest
from invoice_agent.mail.mailbox import RawMail
from invoice_agent.storage.documents import DocumentRepository
from invoice_agent.storage.inbox import InboxRepository
from invoice_agent.storage.users import UserRepository
from tests.doubles import MemoryFileStore
from tests.factories import add_user
from tests.mail.support import MAILBOX, FakeMailbox, mail


def ingest(
    sessions: async_sessionmaker[AsyncSession],
    mailbox: FakeMailbox,
    limits: UploadLimits | None = None,
    on_queued: Callable[[], None] | None = None,
) -> MailIngest:
    return MailIngest(
        mailbox,
        sessions,
        MemoryFileStore(),
        address=MAILBOX,
        max_upload_bytes=10_000,
        limits=limits or UploadLimits(),
        on_queued=on_queued,
    )


async def address_of_new_user(
    sessions: async_sessionmaker[AsyncSession], kind: UserKind = UserKind.MEMBER
) -> tuple[User, str]:
    async with sessions.begin() as session:
        user = await add_user(session, kind)
        token = await UserRepository(session).inbox_token(user.id)
    return user, inbox_address(MAILBOX, token)


async def test_queues_pdfs_sent_to_a_users_address_and_logs_the_mail(
    committed_sessions: async_sessionmaker[AsyncSession],
) -> None:
    user, address = await address_of_new_user(committed_sessions)
    mailbox = FakeMailbox(mail(address))

    taken = await ingest(committed_sessions, mailbox).run()

    async with committed_sessions() as session:
        [document] = (await DocumentRepository(session).list(user.id)).items
        [entry] = await InboxRepository(session).recent(user.id)
    assert taken == 1
    assert (document.filename, document.origin, document.status) == (
        "inv-1042.pdf",
        DocumentOrigin.EMAIL,
        DocumentStatus.QUEUED,
    )
    assert (entry.subject, entry.queued, entry.outcome) == ("Invoice INV-1042", 1, "1 PDF queued")
    assert mailbox.discarded == ["1"]


async def test_leaves_fresh_mail_for_other_inboxes_and_explains_mail_without_pdfs(
    committed_sessions: async_sessionmaker[AsyncSession],
) -> None:
    user, address = await address_of_new_user(committed_sessions)
    mailbox = FakeMailbox(
        mail("invoice.agent.artem+nobody123@gmail.com"),
        mail(address, attachments=[("photo.jpg", b"jpeg", "image/jpeg")]),
    )

    await ingest(committed_sessions, mailbox).run()

    async with committed_sessions() as session:
        entries = await InboxRepository(session).recent(user.id)
    assert [entry.outcome for entry in entries] == ["no PDF attachment was found"]
    assert mailbox.discarded == ["2"]
    assert [mail.uid for mail in mailbox.waiting] == ["1"]


async def test_tells_the_worker_only_when_mail_queued_a_document(
    committed_sessions: async_sessionmaker[AsyncSession],
) -> None:
    _, address = await address_of_new_user(committed_sessions)
    signals: list[str] = []
    mailbox = FakeMailbox(mail(address, attachments=[("photo.jpg", b"jpeg", "image/jpeg")]))

    await ingest(committed_sessions, mailbox, on_queued=lambda: signals.append("photo")).run()
    mailbox.waiting.append(RawMail("2", mail(address), received_at=datetime.now(UTC)))
    await ingest(committed_sessions, mailbox, on_queued=lambda: signals.append("pdf")).run()

    assert signals == ["pdf"]


async def test_clears_mail_nobody_claimed_for_a_day(committed_sessions: async_sessionmaker[AsyncSession]) -> None:
    two_days_ago = datetime.now(UTC) - timedelta(days=2)
    mailbox = FakeMailbox(mail("invoice.agent.artem+nobody123@gmail.com"), received_at=two_days_ago)

    await ingest(committed_sessions, mailbox).run()

    assert mailbox.discarded == ["1"]


async def test_mail_counts_against_the_upload_allowance(committed_sessions: async_sessionmaker[AsyncSession]) -> None:
    user, address = await address_of_new_user(committed_sessions, UserKind.GUEST)
    attachments = [(f"{number}.pdf", f"%PDF-{number}".encode(), "application/pdf") for number in range(3)]
    mailbox = FakeMailbox(mail(address, attachments=attachments))

    await ingest(committed_sessions, mailbox, UploadLimits(guest_total=2)).run()

    async with committed_sessions() as session:
        [entry] = await InboxRepository(session).recent(user.id)
        uploads = await DocumentRepository(session).count_uploads(owner_id=user.id)
    assert uploads == 2
    assert entry.outcome.startswith("2 PDFs queued; 2.pdf: guests can upload 2 documents")


async def test_keeps_the_same_token_for_a_user(session: AsyncSession) -> None:
    user = await add_user(session)
    users = UserRepository(session)

    first = await users.inbox_token(user.id)

    assert await users.inbox_token(user.id) == first
    assert await users.find_by_inbox_token(first) == user


async def test_never_throws_away_mail_whose_arrival_time_is_unknown(
    committed_sessions: async_sessionmaker[AsyncSession],
) -> None:
    mailbox = FakeMailbox(mail("invoice.agent.artem+nobody123@gmail.com"))
    mailbox.waiting = [RawMail(raw.uid, raw.content) for raw in mailbox.waiting]

    await ingest(committed_sessions, mailbox).run()

    assert mailbox.discarded == []
