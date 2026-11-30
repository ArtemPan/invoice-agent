import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.llm.reader import TokenUsage
from invoice_agent.storage.tables import ChatTurnRow


class ChatTurnRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, user_id: uuid.UUID, usage: TokenUsage) -> None:
        self._session.add(
            ChatTurnRow(user_id=user_id, input_tokens=usage.input_tokens, output_tokens=usage.output_tokens)
        )
        await self._session.flush()

    async def count_since(self, since: datetime, user_id: uuid.UUID | None = None) -> int:
        query = select(func.count()).select_from(ChatTurnRow).where(ChatTurnRow.created_at > since)
        if user_id is not None:
            query = query.where(ChatTurnRow.user_id == user_id)
        return await self._session.scalar(query) or 0
