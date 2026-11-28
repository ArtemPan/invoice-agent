import asyncio

from alembic import context
from sqlalchemy import Connection

from invoice_agent.config import DatabaseSettings
from invoice_agent.storage.db import create_engine
from invoice_agent.storage.tables import Base


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def migrate() -> None:
    database_url = context.config.get_main_option("sqlalchemy.url") or DatabaseSettings().database_url
    engine = create_engine(database_url)
    async with engine.connect() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


asyncio.run(migrate())
