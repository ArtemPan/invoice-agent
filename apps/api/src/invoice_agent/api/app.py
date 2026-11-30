from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.accounts.passwords import Passwords
from invoice_agent.api.container import Container
from invoice_agent.api.errors import register_error_handlers
from invoice_agent.api.origins import guard_origins
from invoice_agent.api.routes import auth, documents, health, inbox, invoices, prices
from invoice_agent.config import Settings
from invoice_agent.extraction.pipeline import ExtractionPipeline
from invoice_agent.invoices.processing import DocumentProcessor
from invoice_agent.invoices.worker import Worker
from invoice_agent.llm.gemini import create_gemini_reader
from invoice_agent.llm.reader import DocumentReader
from invoice_agent.logs import configure_logging
from invoice_agent.mail.ingest import MailIngest
from invoice_agent.mail.mailbox import ImapMailbox, Mailbox
from invoice_agent.maintenance.housekeeping import Housekeeping
from invoice_agent.maintenance.periodic import Periodic
from invoice_agent.storage.db import create_engine, create_session_factory
from invoice_agent.storage.files import DatabaseFileStore, FileStore


def create_app(
    settings: Settings | None = None,
    *,
    reader: DocumentReader | None = None,
    passwords: Passwords | None = None,
    mailbox: Mailbox | None = None,
    start_worker: bool = True,
) -> FastAPI:
    config = settings or Settings.model_validate({})
    configure_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        engine = create_engine(config.database_url)
        sessions = create_session_factory(engine)
        files = DatabaseFileStore(sessions)
        pipeline = ExtractionPipeline(reader or create_gemini_reader(config))
        worker = Worker(
            DocumentProcessor(sessions, files, pipeline),
            concurrency=config.worker_concurrency,
            idle_delay=config.worker_idle_seconds,
        )
        housekeeping = Periodic(
            Housekeeping(sessions).run, interval=config.housekeeping_interval_seconds, name="housekeeping"
        )
        mail = mail_ingest(config, mailbox, sessions, files)
        mail_poller = Periodic(mail.run, interval=config.mail_poll_seconds, name="mail") if mail else None
        app.state.container = Container(
            settings=config, sessions=sessions, files=files, passwords=passwords or Passwords(), mail=mail
        )
        if start_worker:
            worker.start()
            housekeeping.start()
            if mail_poller is not None:
                mail_poller.start()
        try:
            yield
        finally:
            if mail_poller is not None:
                await mail_poller.stop()
            await housekeeping.stop()
            await worker.stop()
            await engine.dispose()

    app = FastAPI(title="Invoice Agent", version="0.2.0", lifespan=lifespan)
    register_error_handlers(app)
    guard_origins(app, config.allowed_origins)
    app.include_router(auth.router)
    app.include_router(documents.router)
    app.include_router(invoices.router)
    app.include_router(prices.router)
    app.include_router(inbox.router)
    app.include_router(health.router)
    return app


def mail_ingest(
    config: Settings, mailbox: Mailbox | None, sessions: async_sessionmaker[AsyncSession], files: FileStore
) -> MailIngest | None:
    if config.mailbox_address is None:
        return None
    if mailbox is None:
        if not config.mail_enabled or config.imap_password is None:
            return None
        mailbox = ImapMailbox(config.imap_host, config.mailbox_address, config.imap_password.get_secret_value())
    return MailIngest(
        mailbox,
        sessions,
        files,
        address=config.mailbox_address,
        max_upload_bytes=config.max_upload_bytes,
        limits=config.upload_limits,
    )
