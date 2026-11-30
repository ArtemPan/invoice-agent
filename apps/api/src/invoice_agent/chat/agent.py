from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date

from pydantic import ValidationError

from invoice_agent.chat.model import ChatModel, Json, Message, ToolCall, ToolResult, ToolSpec
from invoice_agent.chat.tools import TOOLS, TOOLS_BY_NAME, DocumentRef
from invoice_agent.invoices.records import DocumentRecord
from invoice_agent.llm.prompts import chat_prompt
from invoice_agent.llm.reader import TokenUsage

MAX_ROUNDS = 5
GAVE_UP = (
    "I could not work that out from your invoices. Try a narrower question, for example one supplier or one month."
)
SPECS = tuple(ToolSpec(tool.name, tool.description, tool.parameters()) for tool in TOOLS)


@dataclass(frozen=True)
class Step:
    tool: str
    arguments: Json


@dataclass(frozen=True)
class Answer:
    text: str
    steps: tuple[Step, ...]
    documents: tuple[DocumentRef, ...]
    usage: TokenUsage


class ChatAgent:
    def __init__(self, model: ChatModel, today: Callable[[], date] = date.today) -> None:
        self._model = model
        self._today = today

    async def answer(self, history: Sequence[Message], records: Sequence[DocumentRecord]) -> Answer:
        session = self._model.open(instructions=chat_prompt(self._today().isoformat()), tools=SPECS, history=history)
        steps: list[Step] = []
        documents: dict[object, DocumentRef] = {}
        usage = TokenUsage()
        for _ in range(MAX_ROUNDS):
            reply = await session.reply()
            usage += reply.usage
            if not reply.calls:
                return Answer(reply.text.strip() or GAVE_UP, tuple(steps), tuple(documents.values()), usage)
            results: list[ToolResult] = []
            for call in reply.calls:
                steps.append(Step(call.name, call.arguments))
                result, found = run_tool(call, records)
                documents.update((document.id, document) for document in found)
                results.append(ToolResult(call, result))
            session.add_results(results)
        return Answer(GAVE_UP, tuple(steps), tuple(documents.values()), usage)


def run_tool(call: ToolCall, records: Sequence[DocumentRecord]) -> tuple[Json, list[DocumentRef]]:
    tool = TOOLS_BY_NAME.get(call.name)
    if tool is None:
        return {"error": f"there is no tool called {call.name}"}, []
    try:
        output = tool.call(records, call.arguments)
    except ValidationError as error:
        return {"error": f"the arguments were not valid: {error.errors(include_url=False)}"}, []
    return output.result, output.documents
