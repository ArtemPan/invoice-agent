import asyncio
import imaplib
import time
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

INBOX = "INBOX"


@dataclass(frozen=True)
class RawMail:
    uid: str
    content: bytes
    folder: str = INBOX
    received_at: datetime | None = None


class Mailbox(Protocol):
    async def collect(self, limit: int) -> list[RawMail]: ...

    async def discard(self, mails: Sequence[RawMail]) -> None: ...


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


def received_at(fetched: object) -> datetime | None:
    match fetched:
        case (bytes() as envelope, bytes()):
            parsed = imaplib.Internaldate2tuple(envelope)
            return datetime.fromtimestamp(time.mktime(parsed), UTC) if parsed else None
        case _:
            return None


def quoted(folder: str) -> str:
    return f'"{folder}"'


class ImapMailbox:
    def __init__(self, host: str, user: str, password: str) -> None:
        self._host = host
        self._user = user
        self._password = password

    async def collect(self, limit: int) -> list[RawMail]:
        return await asyncio.to_thread(self._collect, limit)

    async def discard(self, mails: Sequence[RawMail]) -> None:
        if mails:
            await asyncio.to_thread(self._discard, list(mails))

    def _connect(self) -> tuple[imaplib.IMAP4_SSL, list[bytes]]:
        connection = imaplib.IMAP4_SSL(self._host)
        connection.login(self._user, self._password)
        _, listing = connection.list()
        return connection, [line for line in listing if isinstance(line, bytes)]

    def _collect(self, limit: int) -> list[RawMail]:
        connection, listing = self._connect()
        try:
            mails: list[RawMail] = []
            for folder in [INBOX, *filter(None, [junk_folder(listing)])]:
                if len(mails) >= limit:
                    break
                connection.select(quoted(folder))
                _, found = connection.uid("SEARCH", "ALL")
                newest_first = [uid.decode() for uid in reversed(bytes(found[0] or b"").split())]
                for uid in newest_first[: limit - len(mails)]:
                    _, fetched = connection.uid("FETCH", uid, "(INTERNALDATE RFC822)")
                    body = content_of(fetched[0])
                    if body is not None:
                        mails.append(RawMail(uid, body, folder, received_at(fetched[0])))
            return mails
        finally:
            connection.logout()

    def _discard(self, mails: list[RawMail]) -> None:
        by_folder: defaultdict[str, list[str]] = defaultdict(list)
        for mail in mails:
            by_folder[mail.folder].append(mail.uid)
        connection, listing = self._connect()
        try:
            trash = trash_folder(listing)
            for folder, uids in by_folder.items():
                connection.select(quoted(folder))
                for uid in uids:
                    if trash is not None:
                        connection.uid("MOVE", uid, quoted(trash))
                    else:
                        connection.uid("STORE", uid, "+FLAGS", "(\\Deleted)")
                connection.expunge()
        finally:
            connection.logout()
