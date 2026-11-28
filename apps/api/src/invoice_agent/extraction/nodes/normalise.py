from typing import Any

from invoice_agent.extraction.normalise import normalise
from invoice_agent.extraction.state import PipelineState
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice

NO_FIELDS = Issue.error("missing_field", "invoice", "the document was recognised as an invoice but no fields came back")


def normalise_node(state: PipelineState) -> dict[str, Any]:
    extracted = state["payload"].invoice if state["payload"] else None
    if extracted is None:
        return {"invoice": None, "issues": [NO_FIELDS]}

    result = normalise(extracted)
    if isinstance(result, Invoice):
        return {"invoice": result, "issues": []}
    return {"invoice": None, "issues": result}
