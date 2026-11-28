from dataclasses import replace
from decimal import Decimal

from invoice_agent.evaluation.ground_truth import GroundTruth, SampleCategory
from invoice_agent.evaluation.metrics import SampleOutcome, percentile, summarise
from invoice_agent.evaluation.pricing import price_for
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.statuses import DocumentKind, DocumentStatus
from invoice_agent.llm.reader import TokenUsage
from tests.factories import make_invoice


def truth(sample_id: str, category: SampleCategory, invoice: Invoice | None, **fields: object) -> GroundTruth:
    values: dict[str, object] = {
        "sample_id": sample_id,
        "file": f"{sample_id}.pdf",
        "category": category,
        "template": "classic",
        "expected_kind": DocumentKind.INVOICE,
        "expected_status": DocumentStatus.VALID,
        "invoice": invoice,
    }
    return GroundTruth.model_validate(values | fields)


def perfect(sample: GroundTruth) -> SampleOutcome:
    return SampleOutcome(
        truth=sample,
        status=sample.expected_status,
        kind=sample.expected_kind,
        issue_codes=sample.expected_issue_codes,
        invoice=sample.invoice,
        attempts=1,
        seconds=2.0,
        usage=TokenUsage(1000, 400),
    )


REGULAR = truth("001", SampleCategory.REGULAR, make_invoice())
BROKEN = truth(
    "002",
    SampleCategory.BROKEN,
    make_invoice(total=Decimal("1460.00")),
    expected_status=DocumentStatus.NEEDS_REVIEW,
    expected_issue_codes=("total_mismatch",),
)
NEWSLETTER = truth(
    "003", SampleCategory.NON_INVOICE, None, expected_kind=DocumentKind.OTHER, expected_status=DocumentStatus.REJECTED
)


def test_a_perfect_run_scores_full_marks() -> None:
    metrics = summarise([perfect(REGULAR), perfect(BROKEN), perfect(NEWSLETTER)], "gemini-3.5-flash-lite")

    assert metrics.all_fields.share == 1.0
    assert metrics.invoices_fully_correct.total == 2
    assert metrics.status_correct.share == 1.0
    assert metrics.broken_detected.hits == 1
    assert metrics.mistakes == []


def test_records_each_wrong_field_as_a_mistake() -> None:
    misread = replace(perfect(REGULAR), invoice=make_invoice(total=Decimal("1400.00")))

    metrics = summarise([misread], "gemini-3.5-flash-lite")

    assert metrics.field_accuracy["total"].share == 0.0
    assert metrics.invoices_fully_correct.hits == 0
    [mistake] = metrics.mistakes
    assert (mistake.field, mistake.expected, mistake.actual) == ("total", "1440.00", "1400.00")


def test_a_broken_invoice_counts_as_detected_only_with_the_right_issue() -> None:
    missed = replace(perfect(BROKEN), status=DocumentStatus.VALID, issue_codes=())

    assert summarise([missed], "gemini-3.5-flash-lite").broken_detected.hits == 0


def test_counts_repairs_and_failures() -> None:
    repaired = replace(perfect(REGULAR), attempts=2)
    failed = replace(perfect(NEWSLETTER), status=DocumentStatus.FAILED, kind=None)

    metrics = summarise([repaired, failed], "gemini-3.5-flash-lite")

    assert (metrics.repaired, metrics.failed) == (1, 1)
    assert metrics.kind_correct.hits == 1


def test_estimates_cost_per_hundred_documents_from_list_prices() -> None:
    metrics = summarise([perfect(REGULAR)], "gemini-3.5-flash-lite")

    assert metrics.cost_per_100_usd == Decimal("0.13")


def test_knows_prices_only_for_listed_models() -> None:
    assert price_for("gemini-3.5-flash-lite-preview-11") == price_for("gemini-3.5-flash-lite")
    assert price_for("gemini-3.5-flash") != price_for("gemini-3.5-flash-lite")
    assert price_for("claude-haiku") is None


def test_percentile_picks_the_nearest_rank() -> None:
    assert percentile([1.0, 2.0, 3.0, 4.0, 10.0], 0.95) == 10.0
    assert percentile([], 0.95) == 0.0
