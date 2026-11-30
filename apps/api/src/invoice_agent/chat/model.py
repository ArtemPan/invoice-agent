from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from invoice_agent.llm.reader import TokenUsage

type Json = dict[str, Any]


@dataclass(frozen=True)
class Message:
    role: Literal["user", "assistant"]
    text: str


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: Json


@dataclass(frozen=True)
class ToolCall:
    id: str | None
    name: str
    arguments: Json


@dataclass(frozen=True)
class ToolResult:
    call: ToolCall
    result: Json


@dataclass(frozen=True)
class ModelReply:
    text: str
    calls: tuple[ToolCall, ...] = ()
    usage: TokenUsage = TokenUsage()


class ChatSession(Protocol):
    async def reply(self) -> ModelReply: ...

    def add_results(self, results: Sequence[ToolResult]) -> None: ...


class ChatModel(Protocol):
    def open(self, *, instructions: str, tools: Sequence[ToolSpec], history: Sequence[Message]) -> ChatSession: ...
