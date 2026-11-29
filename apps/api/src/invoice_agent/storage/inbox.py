import uuid
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.mail.inbox import InboxEntry
from invoice_agent.storage.tables import InboxMessageRow

SENDER_LENGTH = 255
SUBJECT_LENGTH = 500


class InboxRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, user_id: uuid.UUID, *, sender: str, subject: str, queued: int, outcome: str) -> None:
        self._session.add(
            InboxMessageRow(
                user_id=user_id,
                sender=sender[:SENDER_LENGTH],
                subject=subject[:SUBJECT_LENGTH],
                queued=queued,
                outcome=outcome,
            )
        )
        await self._session.flush()

    async def recent(self, user_id: uuid.UUID, limit: int = 10) -> list[InboxEntry]:
        rows = await self._session.scalars(
            select(InboxMessageRow)
            .where(InboxMessageRow.user_id == user_id)
            .order_by(InboxMessageRow.received_at.desc(), InboxMessageRow.id.desc())
            .limit(limit)
        )
        return [InboxEntry(row.id, row.received_at, row.sender, row.subject, row.queued, row.outcome) for row in rows]

    async def delete_before(self, cutoff: datetime) -> int:
        result = await self._session.execute(
            delete(InboxMessageRow).where(InboxMessageRow.received_at < cutoff).returning(InboxMessageRow.id)
        )
        return len(result.all())
