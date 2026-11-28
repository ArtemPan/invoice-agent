from collections import deque

from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.llm.document import Document
from invoice_agent.llm.reader import Feedback, ReadResult, TokenUsage


class FakeReader:
    def __init__(self, *outcomes: ReadPayload | Exception) -> None:
        self._outcomes = deque(outcomes)
        self.calls: list[tuple[Document, Feedback | None]] = []

    async def read(self, document: Document, feedback: Feedback | None = None) -> ReadResult:
        self.calls.append((document, feedback))
        if not self._outcomes:
            raise AssertionError("FakeReader was called more times than outcomes were given")
        outcome = self._outcomes.popleft()
        if isinstance(outcome, Exception):
            raise outcome
        return ReadResult(payload=outcome, model_version="fake-model", usage=TokenUsage(1000, 200))
