import httpx

from invoice_agent.chat.model import ModelReply, ToolCall
from tests.api.conftest import ClientFactory
from tests.api.support import sign_up
from tests.chat.support import ScriptedModel


async def test_answers_a_question_about_the_users_own_invoices(make_client: ClientFactory) -> None:
    model = ScriptedModel(
        ModelReply("", (ToolCall(None, "needs_attention", {}),)),
        ModelReply("Nothing needs your attention."),
    )
    async with make_client(chat_model=model) as client:
        await sign_up(client)
        response = await client.post("/chat", json={"messages": [{"role": "user", "text": "Anything to review?"}]})

    assert response.status_code == 200
    assert response.json() == {
        "answer": "Nothing needs your attention.",
        "steps": [{"tool": "needs_attention", "arguments": {}}],
        "documents": [],
    }


async def test_asks_for_a_question_last_and_a_session(client: httpx.AsyncClient, anonymous: httpx.AsyncClient) -> None:
    answered = await client.post("/chat", json={"messages": [{"role": "assistant", "text": "Hello"}]})
    await client.post("/auth/logout")
    signed_out = await anonymous.post("/chat", json={"messages": [{"role": "user", "text": "Hi"}]})

    assert (answered.status_code, answered.json()["error"]["code"]) == (422, "invalid_request")
    assert signed_out.status_code == 401


async def test_says_when_the_chat_limit_is_reached(make_client: ClientFactory) -> None:
    async with make_client(chat_model=ScriptedModel(ModelReply("Hi.")), chat_daily_cap=1) as client:
        await sign_up(client)
        question = {"messages": [{"role": "user", "text": "Hi"}]}
        await client.post("/chat", json=question)

        refused = await client.post("/chat", json=question)

    assert (refused.status_code, refused.json()["error"]["code"]) == (429, "chat_limit_reached")
