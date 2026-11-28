from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.storage.tables import FailedLoginRow


class FailedLoginRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, email: str, attempted_at: datetime) -> None:
        self._session.add(FailedLoginRow(email=email, attempted_at=attempted_at))
        await self._session.flush()

    async def count_since(self, email: str, since: datetime) -> int:
        count = await self._session.scalar(
            select(func.count())
            .select_from(FailedLoginRow)
            .where(FailedLoginRow.email == email, FailedLoginRow.attempted_at > since)
        )
        return count or 0

    async def delete_before(self, cutoff: datetime) -> int:
        result = await self._session.execute(
            delete(FailedLoginRow).where(FailedLoginRow.attempted_at < cutoff).returning(FailedLoginRow.id)
        )
        return len(result.all())
