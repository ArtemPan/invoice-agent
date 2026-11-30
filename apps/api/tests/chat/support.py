from collections.abc import Sequence

from invoice_agent.chat.model import Message, ModelReply, ToolResult, ToolSpec


class ScriptedSession:
    def __init__(self, model: ScriptedModel) -> None:
        self._model = model

    async def reply(self) -> ModelReply:
        return self._model.replies.pop(0)

    def add_results(self, results: Sequence[ToolResult]) -> None:
        self._model.results.append(list(results))


class ScriptedModel:
    def __init__(self, *replies: ModelReply) -> None:
        self.replies = list(replies)
        self.results: list[list[ToolResult]] = []
        self.opened: list[tuple[str, tuple[str, ...], tuple[Message, ...]]] = []

    def open(self, *, instructions: str, tools: Sequence[ToolSpec], history: Sequence[Message]) -> ScriptedSession:
        self.opened.append((instructions, tuple(tool.name for tool in tools), tuple(history)))
        return ScriptedSession(self)
