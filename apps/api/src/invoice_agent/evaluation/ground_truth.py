from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.statuses import DocumentKind, DocumentStatus


class SampleCategory(StrEnum):
    REGULAR = "regular"
    BROKEN = "broken"
    SCANNED = "scanned"
    NON_INVOICE = "non_invoice"


class GroundTruth(BaseModel):
    model_config = ConfigDict(frozen=True)

    sample_id: str
    file: str
    category: SampleCategory
    template: str
    expected_kind: DocumentKind
    expected_status: DocumentStatus
    expected_issue_codes: tuple[str, ...] = ()
    invoice: Invoice | None = None


def load_ground_truth(samples_dir: Path) -> list[GroundTruth]:
    return [
        GroundTruth.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted(samples_dir.glob("*.json"))
        if path.name != "manifest.json"
    ]
