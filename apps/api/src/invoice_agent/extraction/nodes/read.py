from collections.abc import Coroutine
from typing import Any, Protocol

from invoice_agent.extraction.state import PipelineState
from invoice_agent.invoices.statuses import DocumentKind, DocumentStatus
from invoice_agent.llm.errors import ReaderUnavailable
from invoice_agent.llm.reader import DocumentReader, Feedback


class AsyncNode(Protocol):
    def __call__(self, state: PipelineState) -> Coroutine[Any, Any, dict[str, Any]]: ...


def make_read_node(reader: DocumentReader) -> AsyncNode:
    async def read(state: PipelineState) -> dict[str, Any]:
        return await call_reader(reader, state, feedback=None)

    return read


async def call_reader(reader: DocumentReader, state: PipelineState, feedback: Feedback | None) -> dict[str, Any]:
    attempt = state["attempt"] + 1
    try:
        result = await reader.read(state["document"], feedback)
    except ReaderUnavailable as error:
        return {"attempt": attempt, "status": DocumentStatus.FAILED, "error": str(error)}

    update: dict[str, Any] = {
        "attempt": attempt,
        "payload": result.payload,
        "model_version": result.model_version,
        "usage": result.usage,
    }
    if result.payload.kind is not DocumentKind.INVOICE:
        update["status"] = DocumentStatus.REJECTED
    return update
