from collections.abc import AsyncGenerator, AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.api.app import create_app
from invoice_agent.config import Settings
from invoice_agent.llm.fake import FakeReader
from invoice_agent.mail.mailbox import Mailbox
from tests.api.support import sign_up
from tests.conftest import TEST_DATABASE_URL
from tests.doubles import fast_passwords

type ClientFactory = Callable[..., AbstractAsyncContextManager[httpx.AsyncClient]]


@pytest.fixture
def make_client(committed_sessions: async_sessionmaker[AsyncSession]) -> ClientFactory:
    @asynccontextmanager
    async def client(
        reader: FakeReader | None = None,
        *,
        start_worker: bool = False,
        mailbox: Mailbox | None = None,
        **overrides: Any,
    ) -> AsyncGenerator[httpx.AsyncClient]:
        settings = Settings.model_validate(
            {
                "gemini_api_key": SecretStr("unused"),
                "database_url": TEST_DATABASE_URL,
                "max_upload_mb": 1,
                "worker_concurrency": 1,
                "worker_idle_seconds": 0.05,
                "cookie_secure": False,
            }
            | overrides
        )
        app = create_app(
            settings,
            reader=reader or FakeReader(),
            passwords=fast_passwords(),
            mailbox=mailbox,
            start_worker=start_worker,
        )
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
                yield http

    return client


@pytest.fixture
async def anonymous(make_client: ClientFactory) -> AsyncIterator[httpx.AsyncClient]:
    async with make_client() as http:
        yield http


@pytest.fixture
async def client(anonymous: httpx.AsyncClient) -> httpx.AsyncClient:
    await sign_up(anonymous)
    return anonymous
