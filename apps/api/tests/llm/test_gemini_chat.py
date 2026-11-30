import pytest
from google.genai import errors, types

from invoice_agent.chat.errors import ChatUnavailable
from invoice_agent.chat.model import Message, ToolCall, ToolResult, ToolSpec
from invoice_agent.llm.gemini_chat import GeminiChatModel
from invoice_agent.llm.reader import TokenUsage
from tests.llm.test_gemini import StubModels

TOOL = ToolSpec("needs_attention", "List invoices waiting for review.", {"type": "object", "properties": {}})


def model_turn(*parts: types.Part) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=list(parts)))],
        usage_metadata=types.GenerateContentResponseUsageMetadata(prompt_token_count=50, candidates_token_count=5),
    )


def calling_a_tool() -> types.GenerateContentResponse:
    call = types.FunctionCall(id="call-1", name="needs_attention", args={})
    return model_turn(types.Part(function_call=call, thought_signature=b"signed"))


async def test_turns_a_function_call_into_a_tool_call_and_sends_the_result_back() -> None:
    models = StubModels(calling_a_tool(), model_turn(types.Part(text="Nothing needs attention.")))
    session = GeminiChatModel(models, "gemini-test", retry_delay=0).open(
        instructions="Answer questions.", tools=[TOOL], history=[Message("user", "Anything to review?")]
    )

    first = await session.reply()
    session.add_results([ToolResult(first.calls[0], {"count": 0, "invoices": []})])
    second = await session.reply()

    assert first.calls == (ToolCall("call-1", "needs_attention", {}),)
    assert (second.text, second.calls, second.usage) == ("Nothing needs attention.", (), TokenUsage(50, 5))
    question, signed_call, tool_answer = models.requests[1]
    assert question.parts and question.parts[0].text == "Anything to review?"
    assert signed_call.parts and signed_call.parts[0].thought_signature == b"signed"
    assert tool_answer.parts and tool_answer.parts[0].function_response is not None
    assert tool_answer.parts[0].function_response.response == {"count": 0, "invoices": []}


async def test_keeps_earlier_answers_as_model_turns() -> None:
    models = StubModels(model_turn(types.Part(text="Fine.")))
    history = [Message("user", "Hi"), Message("assistant", "Hello"), Message("user", "And now?")]

    await (
        GeminiChatModel(models, "gemini-test", retry_delay=0)
        .open(instructions="x", tools=[TOOL], history=history)
        .reply()
    )

    assert [content.role for content in models.requests[0]] == ["user", "model", "user"]


async def test_reports_the_model_as_unavailable_when_gemini_fails() -> None:
    failure = errors.ClientError(400, {"error": {"code": 400, "message": "bad request"}})
    session = GeminiChatModel(StubModels(failure), "gemini-test", retry_delay=0).open(
        instructions="x", tools=[TOOL], history=[Message("user", "Hi")]
    )

    with pytest.raises(ChatUnavailable):
        await session.reply()
