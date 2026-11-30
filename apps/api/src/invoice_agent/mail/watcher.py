import contextlib
import imaplib
import logging
import threading
from collections.abc import Callable
from typing import Protocol

from invoice_agent.mail.mailbox import INBOX

log = logging.getLogger(__name__)

IDLE_SECONDS = 25 * 60
FIRST_RETRY_SECONDS = 5.0
LONGEST_RETRY_SECONDS = 300.0


class Idler(Protocol):
    def __enter__(self) -> Idler: ...

    def __exit__(self, *details: object) -> None: ...

    def __iter__(self) -> Idler: ...

    def __next__(self) -> tuple[str, list[bytes]]: ...


class IdleConnection(Protocol):
    def login(self, user: str, password: str) -> object: ...

    def select(self, mailbox: str = ..., readonly: bool = ...) -> object: ...

    def idle(self, duration: float | None = None) -> Idler: ...

    def shutdown(self) -> None: ...

    def logout(self) -> object: ...


def imap_connection(host: str) -> Callable[[], IdleConnection]:
    def connect() -> IdleConnection:
        return imaplib.IMAP4_SSL(host)

    return connect


class MailWatcher:
    def __init__(
        self,
        connect: Callable[[], IdleConnection],
        user: str,
        password: str,
        on_new_mail: Callable[[], None],
    ) -> None:
        self._connect = connect
        self._user = user
        self._password = password
        self._on_new_mail = on_new_mail
        self._stopping = threading.Event()
        self._connection: IdleConnection | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stopping.clear()
        self._thread = threading.Thread(target=self._run, name="mail-watcher", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stopping.set()
        if self._connection is not None:
            with contextlib.suppress(OSError, imaplib.IMAP4.error):
                self._connection.shutdown()
        if self._thread is not None:
            self._thread.join(timeout)
            self._thread = None

    def _run(self) -> None:
        delay = FIRST_RETRY_SECONDS
        while not self._stopping.is_set():
            try:
                self._watch()
                delay = FIRST_RETRY_SECONDS
            except Exception:
                if self._stopping.is_set():
                    return
                log.exception("watching the mailbox failed, retrying in %s seconds", delay)
                self._stopping.wait(delay)
                delay = min(delay * 2, LONGEST_RETRY_SECONDS)

    def _watch(self) -> None:
        connection = self._connect()
        self._connection = connection
        try:
            connection.login(self._user, self._password)
            connection.select(INBOX, readonly=True)
            self._on_new_mail()
            while not self._stopping.is_set():
                with connection.idle(duration=IDLE_SECONDS) as idler:
                    for kind, _ in idler:
                        if kind == "EXISTS":
                            self._on_new_mail()
                            break
        finally:
            self._connection = None
            with contextlib.suppress(OSError, imaplib.IMAP4.error):
                connection.logout()
