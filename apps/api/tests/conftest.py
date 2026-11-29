import asyncio
import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from invoice_agent.accounts.users import User
from invoice_agent.storage.db import create_engine
from tests.factories import add_user

API_ROOT = Path(__file__).parents[1]
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://invoice:invoice@localhost:5433/invoice_agent_test"
)


async def create_database_if_missing(database_url: str) -> None:
    url = make_url(database_url)
    server = create_engine(url.set(database="postgres").render_as_string(hide_password=False))
    async with server.connect() as connection:
        await connection.execution_options(isolation_level="AUTOCOMMIT")
        exists = await connection.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
        )
        if not exists:
            await connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    await server.dispose()


def migrate_to_head(database_url: str) -> None:
    config = Config(API_ROOT / "alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")


@pytest.fixture(scope="session")
async def engine() -> AsyncIterator[AsyncEngine]:
    await create_database_if_missing(TEST_DATABASE_URL)
    await asyncio.to_thread(migrate_to_head, TEST_DATABASE_URL)
    engine = create_engine(TEST_DATABASE_URL)
    yield engine
    await engine.dispose()


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
        yield session
        await session.close()
        await transaction.rollback()


@pytest.fixture
async def committed_sessions(engine: AsyncEngine) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    yield async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.execute(
            text("TRUNCATE documents, sessions, failed_logins, stored_files, inbox_messages CASCADE")
        )
        await connection.execute(text("DELETE FROM users WHERE kind <> 'system'"))


@pytest.fixture
async def owner(session: AsyncSession) -> User:
    return await add_user(session)
