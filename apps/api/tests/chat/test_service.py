import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.accounts.users import UserKind
from invoice_agent.chat.agent import ChatAgent
from invoice_agent.chat.errors import ChatLimitReached
from invoice_agent.chat.limits import ChatLimits
from invoice_agent.chat.model import Message, ModelReply
from invoice_agent.chat.service import ChatService
from tests.chat.support import ScriptedModel
from tests.factories import add_user

QUESTION = [Message("user", "Anything to review?")]


async def test_answers_and_counts_each_question_against_the_daily_limit(session: AsyncSession) -> None:
    guest = await add_user(session, UserKind.GUEST)
    model = ScriptedModel(ModelReply("Nothing."), ModelReply("Still nothing."))
    chat = ChatService(session, ChatAgent(model), guest, ChatLimits(guest_daily=2))

    await chat.ask(QUESTION)
    await chat.ask(QUESTION)

    with pytest.raises(ChatLimitReached, match="2 questions in the last 24 hours"):
        await chat.ask(QUESTION)


async def test_stops_everyone_at_the_daily_cap(session: AsyncSession) -> None:
    first, second = await add_user(session), await add_user(session)
    model = ScriptedModel(ModelReply("One."))
    limits = ChatLimits(daily_cap=1)
    await ChatService(session, ChatAgent(model), first, limits).ask(QUESTION)

    with pytest.raises(ChatLimitReached, match="share of questions"):
        await ChatService(session, ChatAgent(model), second, limits).ask(QUESTION)
