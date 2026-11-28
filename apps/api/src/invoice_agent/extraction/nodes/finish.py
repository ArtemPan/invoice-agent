from typing import Any

from invoice_agent.extraction.state import PipelineState
from invoice_agent.invoices.statuses import DocumentStatus


def finish_node(state: PipelineState) -> dict[str, Any]:
    status = DocumentStatus.NEEDS_REVIEW if state["issues"] else DocumentStatus.VALID
    return {"status": status}
