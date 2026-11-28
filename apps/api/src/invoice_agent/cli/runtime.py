import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.accounts.users import User
from invoice_agent.config import Settings
from invoice_agent.extraction.pipeline import ExtractionPipeline
from invoice_agent.invoices.processing import DocumentProcessor
from invoice_agent.invoices.service import DocumentService
from invoice_agent.llm.gemini import create_gemini_reader
from invoice_agent.llm.reader import DocumentReader
from invoice_agent.storage.db import create_engine, create_session_factory
from invoice_agent.storage.files import DatabaseFileStore
from invoice_agent.storage.users import UserRepository


@dataclass(frozen=True)
class Runtime:
    settings: Settings
    sessions: async_sessionmaker[AsyncSession]
    files: DatabaseFileStore
    processor: DocumentProcessor

    async def user(self, user_id: uuid.UUID) -> User:
        async with self.sessions() as session:
            user = await UserRepository(session).get(user_id)
        if user is None:
            raise LookupError(f"user {user_id} does not exist, run the migrations first")
        return user

    def documents(self, session: AsyncSession, owner: User) -> DocumentService:
        return DocumentService(session, self.files, owner, max_upload_bytes=self.settings.max_upload_bytes)


@asynccontextmanager
async def open_runtime(settings: Settings, reader: DocumentReader | None = None) -> AsyncGenerator[Runtime]:
    engine = create_engine(settings.database_url)
    sessions = create_session_factory(engine)
    files = DatabaseFileStore(sessions)
    pipeline = ExtractionPipeline(reader or create_gemini_reader(settings))
    try:
        yield Runtime(settings, sessions, files, DocumentProcessor(sessions, files, pipeline))
    finally:
        await engine.dispose()
