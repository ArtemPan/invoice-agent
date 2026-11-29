import asyncio
import imaplib
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

INBOX = "INBOX"


@dataclass(frozen=True)
class RawMail:
    uid: str
    content: bytes


class Mailbox(Protocol):
    async def collect(self, limit: int) -> list[RawMail]: ...

    async def discard(self, uids: Sequence[str]) -> None: ...


def trash_folder(listing: Sequence[bytes]) -> str | None:
    for line in listing:
        if b"\\Trash" in line:
            return line.rsplit(b' "/" ', 1)[-1].strip().strip(b'"').decode()
    return None


def content_of(fetched: object) -> bytes | None:
    match fetched:
        case (bytes(), bytes() as body):
            return body
        case _:
            return None


class ImapMailbox:
    def __init__(self, host: str, user: str, password: str) -> None:
        self._host = host
        self._user = user
        self._password = password

    async def collect(self, limit: int) -> list[RawMail]:
        return await asyncio.to_thread(self._collect, limit)

    async def discard(self, uids: Sequence[str]) -> None:
        if uids:
            await asyncio.to_thread(self._discard, list(uids))

    def _connect(self) -> imaplib.IMAP4_SSL:
        connection = imaplib.IMAP4_SSL(self._host)
        connection.login(self._user, self._password)
        connection.select(INBOX)
        return connection

    def _collect(self, limit: int) -> list[RawMail]:
        connection = self._connect()
        try:
            _, found = connection.uid("SEARCH", "ALL")
            uids = [uid.decode() for uid in bytes(found[0] or b"").split()][:limit]
            mails: list[RawMail] = []
            for uid in uids:
                _, fetched = connection.uid("FETCH", uid, "(RFC822)")
                body = content_of(fetched[0])
                if body is not None:
                    mails.append(RawMail(uid, body))
            return mails
        finally:
            connection.logout()

    def _discard(self, uids: list[str]) -> None:
        connection = self._connect()
        try:
            _, listing = connection.list()
            trash = trash_folder([line for line in listing if isinstance(line, bytes)])
            for uid in uids:
                if trash is not None:
                    connection.uid("MOVE", uid, f'"{trash}"')
                else:
                    connection.uid("STORE", uid, "+FLAGS", "(\\Deleted)")
            connection.expunge()
        finally:
            connection.logout()
