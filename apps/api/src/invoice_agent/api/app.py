from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from invoice_agent.accounts.passwords import Passwords
from invoice_agent.api.container import Container
from invoice_agent.api.errors import register_error_handlers
from invoice_agent.api.origins import guard_origins
from invoice_agent.api.routes import auth, documents, health, invoices, prices
from invoice_agent.config import Settings
from invoice_agent.extraction.pipeline import ExtractionPipeline
from invoice_agent.invoices.processing import DocumentProcessor
from invoice_agent.invoices.worker import Worker
from invoice_agent.llm.gemini import create_gemini_reader
from invoice_agent.llm.reader import DocumentReader
from invoice_agent.logs import configure_logging
from invoice_agent.maintenance.housekeeping import Housekeeping
from invoice_agent.maintenance.periodic import Periodic
from invoice_agent.storage.db import create_engine, create_session_factory
from invoice_agent.storage.files import DatabaseFileStore


def create_app(
    settings: Settings | None = None,
    *,
    reader: DocumentReader | None = None,
    passwords: Passwords | None = None,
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
        app.state.container = Container(
            settings=config, sessions=sessions, files=files, passwords=passwords or Passwords()
        )
        if start_worker:
            worker.start()
            housekeeping.start()
        try:
            yield
        finally:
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
    app.include_router(health.router)
    return app
