from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.config import Settings
from invoice_agent.extraction.pipeline import ExtractionPipeline
from invoice_agent.invoices.processing import DocumentProcessor
from invoice_agent.llm.gemini import create_gemini_reader
from invoice_agent.llm.reader import DocumentReader
from invoice_agent.storage.db import create_engine, create_session_factory
from invoice_agent.storage.files import LocalFileStore


@dataclass(frozen=True)
class Runtime:
    settings: Settings
    sessions: async_sessionmaker[AsyncSession]
    files: LocalFileStore
    processor: DocumentProcessor


@asynccontextmanager
async def open_runtime(settings: Settings, reader: DocumentReader | None = None) -> AsyncGenerator[Runtime]:
    engine = create_engine(settings.database_url)
    sessions = create_session_factory(engine)
    files = LocalFileStore(settings.storage_dir)
    pipeline = ExtractionPipeline(reader or create_gemini_reader(settings))
    try:
        yield Runtime(settings, sessions, files, DocumentProcessor(sessions, files, pipeline))
    finally:
        await engine.dispose()
