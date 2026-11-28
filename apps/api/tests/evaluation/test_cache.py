from pathlib import Path

from invoice_agent.evaluation.cache import CachingReader
from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.statuses import DocumentKind
from invoice_agent.llm.document import Document
from invoice_agent.llm.fake import FakeReader
from invoice_agent.llm.reader import Feedback, TokenUsage
from tests.factories import make_extracted_invoice

DOCUMENT = Document(filename="001.pdf", content=b"%PDF-001")


async def test_answers_a_repeated_read_from_disk(tmp_path: Path) -> None:
    inner = FakeReader(ReadPayload(kind=DocumentKind.OTHER))

    first = await CachingReader(inner, tmp_path, "gemini-3.5-flash-lite").read(DOCUMENT)
    again = CachingReader(inner, tmp_path, "gemini-3.5-flash-lite")
    second = await again.read(DOCUMENT)

    assert second == first
    assert len(inner.calls) == 1
    assert again.misses == 0
    assert second.usage == TokenUsage(1000, 200)


async def test_keeps_separate_answers_per_model_and_per_repair(tmp_path: Path) -> None:
    inner = FakeReader(*(ReadPayload(kind=DocumentKind.OTHER) for _ in range(3)))
    feedback = Feedback(
        previous=make_extracted_invoice(total="1"), issues=(Issue.error("total_mismatch", "total", "off"),)
    )

    await CachingReader(inner, tmp_path, "gemini-3.5-flash-lite").read(DOCUMENT)
    await CachingReader(inner, tmp_path, "gemini-3.5-flash").read(DOCUMENT)
    await CachingReader(inner, tmp_path, "gemini-3.5-flash-lite").read(DOCUMENT, feedback)

    assert len(inner.calls) == 3


async def test_remembers_how_long_the_model_took(tmp_path: Path) -> None:
    reader = CachingReader(FakeReader(ReadPayload(kind=DocumentKind.OTHER)), tmp_path, "m")
    await reader.read(DOCUMENT)

    replay = CachingReader(FakeReader(), tmp_path, "m")
    await replay.read(DOCUMENT)

    assert replay.seconds_for(DOCUMENT) == reader.seconds_for(DOCUMENT)
