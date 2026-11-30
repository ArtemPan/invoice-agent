from datetime import date

from invoice_agent.chat.agent import GAVE_UP, ChatAgent
from invoice_agent.chat.model import Message, ModelReply, ToolCall
from invoice_agent.llm.reader import TokenUsage
from tests.chat.support import ScriptedModel
from tests.chat.test_tools import RECORDS

QUESTION = (Message("user", "How much did we spend with Northwind?"),)


def agent(model: ScriptedModel) -> ChatAgent:
    return ChatAgent(model, today=lambda: date(2026, 11, 30))


async def test_calls_a_tool_then_answers_from_its_result() -> None:
    model = ScriptedModel(
        ModelReply("", (ToolCall("c1", "spending_by_supplier", {"supplier": "northwind"}),), TokenUsage(100, 10)),
        ModelReply("You spent 300.30 GBP with Northwind.", usage=TokenUsage(200, 20)),
    )

    answer = await agent(model).answer(QUESTION, RECORDS)

    assert answer.text == "You spent 300.30 GBP with Northwind."
    assert [(step.tool, step.arguments) for step in answer.steps] == [
        ("spending_by_supplier", {"supplier": "northwind"})
    ]
    assert answer.usage == TokenUsage(300, 30)
    [[result]] = model.results
    assert result.result["total_by_currency"] == {"GBP": "300.30"}
    instructions, tools, history = model.opened[0]
    assert "Today is 2026-11-30" in instructions
    assert "spending_by_supplier" in tools and history == QUESTION


async def test_collects_the_invoices_the_answer_rests_on() -> None:
    model = ScriptedModel(
        ModelReply("", (ToolCall(None, "search_invoices", {"supplier": "northwind"}),)),
        ModelReply("Two invoices."),
    )

    answer = await agent(model).answer(QUESTION, RECORDS)

    assert [document.label for document in answer.documents] == [
        "N-2 · Northwind Office Supply Ltd",
        "N-1 · Northwind Office Supply Ltd",
    ]


async def test_tells_the_model_about_unknown_tools_and_bad_arguments() -> None:
    model = ScriptedModel(
        ModelReply("", (ToolCall(None, "drop_table", {}), ToolCall(None, "search_invoices", {"limit": 500}))),
        ModelReply("Sorry."),
    )

    await agent(model).answer(QUESTION, RECORDS)

    [[unknown, invalid]] = model.results
    assert unknown.result == {"error": "there is no tool called drop_table"}
    assert str(invalid.result["error"]).startswith("the arguments were not valid")


async def test_gives_up_politely_after_too_many_rounds() -> None:
    loop = ModelReply("", (ToolCall(None, "needs_attention", {}),))
    model = ScriptedModel(*[loop] * 5)

    answer = await agent(model).answer(QUESTION, RECORDS)

    assert answer.text == GAVE_UP
    assert len(answer.steps) == 5
