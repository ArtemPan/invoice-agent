from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.accounts.passwords import Passwords
from invoice_agent.chat.model import ChatModel
from invoice_agent.config import Settings
from invoice_agent.mail.ingest import MailIngest
from invoice_agent.storage.files import FileStore


@dataclass(frozen=True)
class Container:
    settings: Settings
    sessions: async_sessionmaker[AsyncSession]
    files: FileStore
    passwords: Passwords
    chat: ChatModel
    wake_worker: Callable[[], None]
    mail: MailIngest | None = None
