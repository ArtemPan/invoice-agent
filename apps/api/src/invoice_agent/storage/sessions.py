import uuid
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.accounts.users import User
from invoice_agent.storage.mappers import user_from_row
from invoice_agent.storage.tables import SessionRow, UserRow


class SessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, token_digest: str, user_id: uuid.UUID, expires_at: datetime) -> None:
        self._session.add(SessionRow(token_digest=token_digest, user_id=user_id, expires_at=expires_at))
        await self._session.flush()

    async def find_user(self, token_digest: str, now: datetime) -> User | None:
        row = await self._session.scalar(
            select(UserRow)
            .join(SessionRow, SessionRow.user_id == UserRow.id)
            .where(SessionRow.token_digest == token_digest, SessionRow.expires_at > now)
        )
        return user_from_row(row) if row is not None else None

    async def delete(self, token_digest: str) -> None:
        await self._session.execute(delete(SessionRow).where(SessionRow.token_digest == token_digest))

    async def delete_for_user(self, user_id: uuid.UUID) -> None:
        await self._session.execute(delete(SessionRow).where(SessionRow.user_id == user_id))

    async def delete_expired(self, now: datetime) -> int:
        result = await self._session.execute(
            delete(SessionRow).where(SessionRow.expires_at <= now).returning(SessionRow.token_digest)
        )
        return len(result.all())
