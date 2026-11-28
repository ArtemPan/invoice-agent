from typing import Literal

from invoice_agent.extraction.state import PipelineState
from invoice_agent.invoices.issues import Severity
from invoice_agent.invoices.statuses import DocumentStatus

MAX_ATTEMPTS = 2
STOPPED = {DocumentStatus.FAILED, DocumentStatus.REJECTED}


def after_read(state: PipelineState) -> Literal["normalise", "stop"]:
    return "stop" if state["status"] in STOPPED else "normalise"


def after_validate(state: PipelineState) -> Literal["repair", "finish"]:
    has_errors = any(issue.severity is Severity.ERROR for issue in state["issues"])
    return "repair" if has_errors and state["attempt"] < MAX_ATTEMPTS else "finish"
