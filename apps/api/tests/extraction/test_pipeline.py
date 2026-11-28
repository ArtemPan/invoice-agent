from datetime import date

from invoice_agent.extraction.pipeline import ExtractionPipeline
from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.invoices.statuses import DocumentKind, DocumentStatus
from invoice_agent.llm.document import Document
from invoice_agent.llm.errors import ReaderUnavailable
from invoice_agent.llm.fake import FakeReader
from invoice_agent.llm.reader import TokenUsage
from tests.factories import invoice_payload, make_invoice

DOCUMENT = Document(filename="inv-1042.pdf", content=b"%PDF-1.7")
TODAY = date(2026, 11, 28)


async def test_accepts_a_clean_invoice_on_the_first_read() -> None:
    reader = FakeReader(invoice_payload())

    result = await ExtractionPipeline(reader).run(DOCUMENT, TODAY)

    assert result.status is DocumentStatus.VALID
    assert result.invoice == make_invoice()
    assert result.attempts == 1
    assert reader.calls == [(DOCUMENT, None)]


async def test_repairs_a_misread_subtotal_using_the_rule_feedback() -> None:
    reader = FakeReader(invoice_payload(subtotal="1100.00"), invoice_payload())

    result = await ExtractionPipeline(reader).run(DOCUMENT, TODAY)

    assert result.status is DocumentStatus.VALID
    assert result.attempts == 2
    assert result.usage == TokenUsage(2000, 400)
    feedback = reader.calls[1][1]
    assert feedback is not None
    assert feedback.previous.subtotal == "1100.00"
    assert [issue.code for issue in feedback.issues] == ["subtotal_mismatch", "total_mismatch"]


async def test_asks_for_review_when_the_repair_does_not_help() -> None:
    reader = FakeReader(invoice_payload(total=None), invoice_payload(total=None))

    result = await ExtractionPipeline(reader).run(DOCUMENT, TODAY)

    assert result.status is DocumentStatus.NEEDS_REVIEW
    assert result.attempts == 2
    assert result.invoice is None
    assert [(issue.code, issue.field) for issue in result.issues] == [("missing_field", "total")]


async def test_does_not_repair_when_there_are_only_warnings() -> None:
    reader = FakeReader(invoice_payload())

    result = await ExtractionPipeline(reader).run(DOCUMENT, today=date(2026, 11, 1))

    assert result.status is DocumentStatus.NEEDS_REVIEW
    assert [issue.code for issue in result.issues] == ["issue_date_in_future"]
    assert len(reader.calls) == 1


async def test_rejects_a_document_that_is_not_an_invoice() -> None:
    reader = FakeReader(ReadPayload(kind=DocumentKind.OTHER))

    result = await ExtractionPipeline(reader).run(DOCUMENT, TODAY)

    assert result.status is DocumentStatus.REJECTED
    assert result.payload == ReadPayload(kind=DocumentKind.OTHER)
    assert result.invoice is None


async def test_marks_the_document_failed_when_the_model_is_unavailable() -> None:
    reader = FakeReader(ReaderUnavailable("Gemini returned 429 after 3 attempts"))

    result = await ExtractionPipeline(reader).run(DOCUMENT, TODAY)

    assert result.status is DocumentStatus.FAILED
    assert result.error == "Gemini returned 429 after 3 attempts"
    assert result.attempts == 1
