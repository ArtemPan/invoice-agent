from fastapi import APIRouter

from invoice_agent.api.dependencies import ChatServiceDep
from invoice_agent.api.schemas import ChatIn, ChatOut

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("")
async def ask(body: ChatIn, chat: ChatServiceDep) -> ChatOut:
    return ChatOut.from_answer(await chat.ask(body.history()))
