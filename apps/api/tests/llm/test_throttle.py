import asyncio

from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.invoices.statuses import DocumentKind
from invoice_agent.llm.document import Document
from invoice_agent.llm.fake import FakeReader
from invoice_agent.llm.throttle import ThrottledReader

DOCUMENT = Document(filename="inv.pdf", content=b"%PDF")


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0
        self.waits: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds


async def test_spaces_requests_to_stay_under_the_rate_limit() -> None:
    clock = FakeClock()
    inner = FakeReader(*(ReadPayload(kind=DocumentKind.OTHER) for _ in range(3)))
    reader = ThrottledReader(inner, requests_per_minute=12, clock=clock, sleep=clock.sleep)

    await asyncio.gather(*(reader.read(DOCUMENT) for _ in range(3)))

    assert clock.waits == [5.0, 5.0]
    assert len(inner.calls) == 3
