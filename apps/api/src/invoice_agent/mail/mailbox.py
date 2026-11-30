import asyncio
import contextlib
import imaplib
import time
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

INBOX = "INBOX"
COMMAND_TIMEOUT_SECONDS = 60


@dataclass(frozen=True)
class RawMail:
    uid: str
    content: bytes
    folder: str = INBOX
    received_at: datetime | None = None


class Mailbox(Protocol):
    async def collect(self, limit: int) -> list[RawMail]: ...

    async def discard(self, mails: Sequence[RawMail]) -> None: ...

    async def close(self) -> None: ...


def special_folder(listing: Sequence[bytes], flag: bytes) -> str | None:
    for line in listing:
        if flag in line.split(b")")[0]:
            return line.rsplit(b' "/" ', 1)[-1].strip().strip(b'"').decode()
    return None


def trash_folder(listing: Sequence[bytes]) -> str | None:
    return special_folder(listing, b"\\Trash")


def junk_folder(listing: Sequence[bytes]) -> str | None:
    return special_folder(listing, b"\\Junk")


def content_of(fetched: object) -> bytes | None:
    match fetched:
        case (bytes(), bytes() as body):
            return body
        case _:
            return None


def received_at(fetched: Sequence[object]) -> datetime | None:
    for item in fetched:
        match item:
            case (bytes() as envelope, bytes()):
                text = envelope
            case bytes() as text:
                pass
            case _:
                continue
        parsed = imaplib.Internaldate2tuple(text)
        if parsed:
            return datetime.fromtimestamp(time.mktime(parsed), UTC)
    return None


def quoted(folder: str) -> str:
    return f'"{folder}"'


class ImapMailbox:
    def __init__(self, host: str, user: str, password: str) -> None:
        self._host = host
        self._user = user
        self._password = password
        self._connection: imaplib.IMAP4_SSL | None = None
        self._listing: list[bytes] = []

    async def collect(self, limit: int) -> list[RawMail]:
        return await asyncio.to_thread(self._with_connection, lambda connection: self._collect(connection, limit))

    async def discard(self, mails: Sequence[RawMail]) -> None:
        if mails:
            await asyncio.to_thread(self._with_connection, lambda connection: self._discard(connection, list(mails)))

    async def close(self) -> None:
        await asyncio.to_thread(self._drop)

    def _with_connection[T](self, action: Callable[[imaplib.IMAP4_SSL], T]) -> T:
        try:
            return action(self._open())
        except imaplib.IMAP4.abort, OSError:
            self._drop()
            return action(self._open())

    def _open(self) -> imaplib.IMAP4_SSL:
        if self._connection is None:
            connection = imaplib.IMAP4_SSL(self._host, timeout=COMMAND_TIMEOUT_SECONDS)
            connection.login(self._user, self._password)
            _, listing = connection.list()
            self._listing = [line for line in listing if isinstance(line, bytes)]
            self._connection = connection
        return self._connection

    def _drop(self) -> None:
        connection, self._connection = self._connection, None
        if connection is not None:
            with contextlib.suppress(imaplib.IMAP4.error, OSError):
                connection.logout()

    def _collect(self, connection: imaplib.IMAP4_SSL, limit: int) -> list[RawMail]:
        mails: list[RawMail] = []
        for folder in [INBOX, *filter(None, [junk_folder(self._listing)])]:
            if len(mails) >= limit:
                break
            connection.select(quoted(folder))
            _, found = connection.uid("SEARCH", "ALL")
            newest_first = [uid.decode() for uid in reversed(bytes(found[0] or b"").split())]
            for uid in newest_first[: limit - len(mails)]:
                _, fetched = connection.uid("FETCH", uid, "(INTERNALDATE RFC822)")
                body = content_of(fetched[0])
                if body is not None:
                    mails.append(RawMail(uid, body, folder, received_at(fetched)))
        return mails

    def _discard(self, connection: imaplib.IMAP4_SSL, mails: list[RawMail]) -> None:
        by_folder: defaultdict[str, list[str]] = defaultdict(list)
        for mail in mails:
            by_folder[mail.folder].append(mail.uid)
        trash = trash_folder(self._listing)
        for folder, uids in by_folder.items():
            connection.select(quoted(folder))
            for uid in uids:
                if trash is not None:
                    connection.uid("MOVE", uid, quoted(trash))
                else:
                    connection.uid("STORE", uid, "+FLAGS", "(\\Deleted)")
            connection.expunge()
