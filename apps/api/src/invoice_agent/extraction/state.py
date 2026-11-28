import operator
from datetime import date
from typing import Annotated, TypedDict

from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_agent.llm.document import Document
from invoice_agent.llm.reader import TokenUsage


class PipelineState(TypedDict):
    document: Document
    today: date
    attempt: int
    status: DocumentStatus
    issues: list[Issue]
    usage: Annotated[TokenUsage, operator.add]
    payload: ReadPayload | None
    invoice: Invoice | None
    model_version: str | None
    error: str | None


def initial_state(document: Document, today: date) -> PipelineState:
    return {
        "document": document,
        "today": today,
        "attempt": 0,
        "status": DocumentStatus.PROCESSING,
        "issues": [],
        "usage": TokenUsage(),
        "payload": None,
        "invoice": None,
        "model_version": None,
        "error": None,
    }
