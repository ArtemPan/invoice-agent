from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from invoice_agent.api.container import Container
from invoice_agent.api.errors import register_error_handlers
from invoice_agent.api.routes import documents, health, invoices
from invoice_agent.config import Settings
from invoice_agent.extraction.pipeline import ExtractionPipeline
from invoice_agent.invoices.processing import DocumentProcessor
from invoice_agent.invoices.worker import Worker
from invoice_agent.llm.gemini import create_gemini_reader
from invoice_agent.llm.reader import DocumentReader
from invoice_agent.logs import configure_logging
from invoice_agent.storage.db import create_engine, create_session_factory
from invoice_agent.storage.files import LocalFileStore


def create_app(
    settings: Settings | None = None,
    *,
    reader: DocumentReader | None = None,
    start_worker: bool = True,
) -> FastAPI:
    config = settings or Settings.model_validate({})
    configure_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        engine = create_engine(config.database_url)
        sessions = create_session_factory(engine)
        files = LocalFileStore(config.storage_dir)
        pipeline = ExtractionPipeline(reader or create_gemini_reader(config))
        worker = Worker(
            DocumentProcessor(sessions, files, pipeline),
            concurrency=config.worker_concurrency,
            idle_delay=config.worker_idle_seconds,
        )
        app.state.container = Container(settings=config, sessions=sessions, files=files)
        if start_worker:
            worker.start()
        try:
            yield
        finally:
            await worker.stop()
            await engine.dispose()

    app = FastAPI(title="Invoice Agent", version="0.1.0", lifespan=lifespan)
    register_error_handlers(app)
    app.include_router(documents.router)
    app.include_router(invoices.router)
    app.include_router(health.router)
    return app
