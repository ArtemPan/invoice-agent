import pytest

from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.invoices.statuses import DocumentKind
from invoice_agent.llm.document import Document
from invoice_agent.llm.errors import ReaderUnavailable
from invoice_agent.llm.fake import FakeReader

DOCUMENT = Document(filename="inv.pdf", content=b"%PDF")


async def test_plays_back_outcomes_in_order_and_records_calls() -> None:
    reader = FakeReader(ReadPayload(kind=DocumentKind.OTHER), ReaderUnavailable("quota"))

    first = await reader.read(DOCUMENT)
    with pytest.raises(ReaderUnavailable):
        await reader.read(DOCUMENT)

    assert first.payload.kind is DocumentKind.OTHER
    assert len(reader.calls) == 2


async def test_fails_loudly_when_called_more_than_expected() -> None:
    with pytest.raises(AssertionError):
        await FakeReader().read(DOCUMENT)
