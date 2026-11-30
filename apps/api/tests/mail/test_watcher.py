import asyncio
import threading
from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.invoices.limits import UploadLimits
from invoice_agent.mail.ingest import MailIngest
from invoice_agent.mail.runtime import MailRuntime
from invoice_agent.mail.watcher import IdleConnection, Idler, MailWatcher
from tests.doubles import MemoryFileStore
from tests.mail.support import MAILBOX, FakeMailbox


class OneMessageIdler:
    def __init__(self, connection: FakeConnection) -> None:
        self._connection = connection
        self._sent = False

    def __enter__(self) -> Idler:
        return self

    def __exit__(self, *details: object) -> None:
        return None

    def __iter__(self) -> Idler:
        return self

    def __next__(self) -> tuple[str, list[bytes]]:
        if not self._connection.announced:
            self._connection.announced = True
            return "EXISTS", [b"1"]
        self._connection.closed.wait()
        raise OSError("connection shut down")


class FakeConnection:
    def __init__(self) -> None:
        self.announced = False
        self.closed = threading.Event()
        self.selected: list[tuple[str, bool]] = []

    def login(self, user: str, password: str) -> object:
        return "OK"

    def select(self, mailbox: str = "INBOX", readonly: bool = False) -> object:
        self.selected.append((mailbox, readonly))
        return "OK"

    def idle(self, duration: float | None = None) -> Idler:
        return OneMessageIdler(self)

    def shutdown(self) -> None:
        self.closed.set()

    def logout(self) -> object:
        return "BYE"


def test_reads_once_on_connect_and_again_when_mail_arrives() -> None:
    connection = FakeConnection()
    calls: list[str] = []
    arrived = threading.Event()

    def on_new_mail() -> None:
        calls.append("read")
        if len(calls) == 2:
            arrived.set()

    def connect() -> IdleConnection:
        return connection

    watcher = MailWatcher(connect, "user", "password", on_new_mail)
    watcher.start()
    assert arrived.wait(2)
    watcher.stop()

    assert calls == ["read", "read"]
    assert connection.selected == [("INBOX", True)]


async def test_the_runtime_reads_the_mailbox_when_the_watcher_wakes_it(
    committed_sessions: async_sessionmaker[AsyncSession],
) -> None:
    mailbox = FakeMailbox()
    ingest = MailIngest(
        mailbox, committed_sessions, MemoryFileStore(), address=MAILBOX, max_upload_bytes=1000, limits=UploadLimits()
    )

    def watcher(on_new_mail: Callable[[], None]) -> MailWatcher:
        return MailWatcher(FakeConnection, "user", "password", on_new_mail)

    runtime = MailRuntime(ingest, poll_seconds=3600, watcher=watcher)
    runtime.start()
    for _ in range(50):
        if ingest.checked_at is not None:
            break
        await asyncio.sleep(0.02)
    await runtime.stop()

    assert ingest.checked_at is not None
    assert mailbox.closed
