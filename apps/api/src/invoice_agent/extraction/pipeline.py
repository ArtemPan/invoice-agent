from dataclasses import dataclass
from datetime import date

from invoice_agent.extraction.graph import build_graph
from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.extraction.state import initial_state
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_agent.llm.document import Document
from invoice_agent.llm.reader import DocumentReader, TokenUsage


@dataclass(frozen=True)
class PipelineResult:
    status: DocumentStatus
    attempts: int
    usage: TokenUsage
    issues: tuple[Issue, ...]
    invoice: Invoice | None
    payload: ReadPayload | None
    model_version: str | None
    error: str | None


class ExtractionPipeline:
    def __init__(self, reader: DocumentReader) -> None:
        self._graph = build_graph(reader)

    async def run(self, document: Document, today: date) -> PipelineResult:
        output = await self._graph.ainvoke(initial_state(document, today), version="v2")
        state = output.value
        return PipelineResult(
            status=state["status"],
            attempts=state["attempt"],
            usage=state["usage"],
            issues=tuple(state["issues"]),
            invoice=state["invoice"],
            payload=state["payload"],
            model_version=state["model_version"],
            error=state["error"],
        )
