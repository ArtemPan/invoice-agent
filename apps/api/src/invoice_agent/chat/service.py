from collections.abc import Callable, Sequence
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.accounts.users import User, UserKind
from invoice_agent.chat.agent import Answer, ChatAgent
from invoice_agent.chat.errors import ChatLimitReached
from invoice_agent.chat.limits import ChatLimits
from invoice_agent.chat.model import Message
from invoice_agent.clock import utc_now
from invoice_agent.storage.chats import ChatTurnRepository
from invoice_agent.storage.documents import DocumentRepository

DAY = timedelta(days=1)


class ChatService:
    def __init__(
        self,
        session: AsyncSession,
        agent: ChatAgent,
        user: User,
        limits: ChatLimits,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._session = session
        self._agent = agent
        self._user = user
        self._limits = limits
        self._clock = clock
        self._turns = ChatTurnRepository(session)

    async def ask(self, history: Sequence[Message]) -> Answer:
        await self._check_limits()
        records = await DocumentRepository(self._session).list_with_invoices(self._user.id)
        answer = await self._agent.answer(history, records)
        await self._turns.add(self._user.id, answer.usage)
        await self._session.commit()
        return answer

    async def _check_limits(self) -> None:
        if self._user.kind is UserKind.SYSTEM:
            return
        since = self._clock() - DAY
        allowed = self._limits.guest_daily if self._user.kind is UserKind.GUEST else self._limits.member_daily
        if await self._turns.count_since(since, self._user.id) >= allowed:
            raise ChatLimitReached(f"you have asked {allowed} questions in the last 24 hours, please come back later")
        if await self._turns.count_since(since) >= self._limits.daily_cap:
            raise ChatLimitReached("the demo has answered its share of questions for today, please come back tomorrow")
