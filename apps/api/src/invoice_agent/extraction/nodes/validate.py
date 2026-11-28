from typing import Any

from invoice_agent.extraction.state import PipelineState
from invoice_agent.invoices.rules import validate


def validate_node(state: PipelineState) -> dict[str, Any]:
    invoice = state["invoice"]
    if invoice is None:
        return {}
    return {"issues": validate(invoice, state["today"])}
