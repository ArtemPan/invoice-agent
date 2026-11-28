from datetime import date
from pathlib import Path

from invoice_agent.evaluation.cache import CachingReader
from invoice_agent.evaluation.ground_truth import GroundTruth, SampleCategory
from invoice_agent.evaluation.metrics import summarise
from invoice_agent.evaluation.report import render_report
from invoice_agent.evaluation.runner import run_evaluation
from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.invoices.statuses import DocumentKind, DocumentStatus
from invoice_agent.llm.fake import FakeReader
from tests.factories import invoice_payload, make_invoice


def write_sample(folder: Path, truth: GroundTruth, content: bytes) -> None:
    (folder / truth.file).write_bytes(content)
    (folder / f"{truth.sample_id}.json").write_text(truth.model_dump_json(), encoding="utf-8")


async def test_runs_every_sample_and_produces_a_report(tmp_path: Path) -> None:
    samples = tmp_path / "samples"
    samples.mkdir()
    write_sample(
        samples,
        GroundTruth(
            sample_id="001",
            file="001.pdf",
            category=SampleCategory.REGULAR,
            template="classic",
            expected_kind=DocumentKind.INVOICE,
            expected_status=DocumentStatus.VALID,
            invoice=make_invoice(),
        ),
        b"%PDF-invoice",
    )
    write_sample(
        samples,
        GroundTruth(
            sample_id="002",
            file="002.pdf",
            category=SampleCategory.NON_INVOICE,
            template="newsletter",
            expected_kind=DocumentKind.OTHER,
            expected_status=DocumentStatus.REJECTED,
        ),
        b"%PDF-newsletter",
    )
    (samples / "manifest.json").write_text("[]", encoding="utf-8")
    reader = CachingReader(
        FakeReader(invoice_payload(), ReadPayload(kind=DocumentKind.OTHER)), tmp_path / "cache", "gemini-3.5-flash-lite"
    )

    outcomes = await run_evaluation(samples, reader, date(2026, 11, 28), concurrency=1)
    metrics = summarise(outcomes, "gemini-3.5-flash-lite")
    report = render_report(
        metrics, model="gemini-3.5-flash-lite", model_version="fake-model", run_date=date(2026, 11, 28)
    )

    assert [outcome.status for outcome in outcomes] == [DocumentStatus.VALID, DocumentStatus.REJECTED]
    assert metrics.status_correct.share == 1.0
    assert "| Fields extracted correctly | 100.0% (" in report
    assert "## Mistakes\n\nNone." in report
