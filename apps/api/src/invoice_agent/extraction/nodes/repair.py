from typing import Any

from invoice_agent.extraction.nodes.read import AsyncNode, call_reader
from invoice_agent.extraction.schema import ExtractedInvoice
from invoice_agent.extraction.state import PipelineState
from invoice_agent.llm.reader import DocumentReader, Feedback


def make_repair_node(reader: DocumentReader) -> AsyncNode:
    async def repair(state: PipelineState) -> dict[str, Any]:
        previous = state["payload"].invoice if state["payload"] else None
        feedback = Feedback(previous=previous or ExtractedInvoice(), issues=tuple(state["issues"]))
        return await call_reader(reader, state, feedback)

    return repair
