from datetime import datetime
from typing import Protocol

from sqlalchemy import delete, exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from invoice_agent.storage.tables import DocumentRow, StoredFileRow


class FileStore(Protocol):
    async def save(self, key: str, content: bytes) -> None: ...

    async def load(self, key: str) -> bytes: ...


class StoredFileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, key: str, content: bytes) -> None:
        statement = insert(StoredFileRow).values(key=key, content=content, size_bytes=len(content))
        await self._session.execute(statement.on_conflict_do_nothing(index_elements=[StoredFileRow.key]))

    async def load(self, key: str) -> bytes:
        content = await self._session.scalar(select(StoredFileRow.content).where(StoredFileRow.key == key))
        if content is None:
            raise FileNotFoundError(key)
        return content

    async def delete_orphans(self, created_before: datetime) -> int:
        referenced = exists().where(DocumentRow.storage_key == StoredFileRow.key)
        result = await self._session.execute(
            delete(StoredFileRow)
            .where(StoredFileRow.created_at < created_before, ~referenced)
            .returning(StoredFileRow.key)
        )
        return len(result.all())


class DatabaseFileStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def save(self, key: str, content: bytes) -> None:
        async with self._sessions.begin() as session:
            await StoredFileRepository(session).save(key, content)

    async def load(self, key: str) -> bytes:
        async with self._sessions() as session:
            return await StoredFileRepository(session).load(key)
