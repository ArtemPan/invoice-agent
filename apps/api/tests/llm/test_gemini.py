from collections import deque

import httpx2
import pytest
from google.genai import errors, types

from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.statuses import DocumentKind
from invoice_agent.llm.document import Document
from invoice_agent.llm.errors import ReaderUnavailable
from invoice_agent.llm.gemini import GeminiReader
from invoice_agent.llm.reader import Feedback, TokenUsage
from tests.factories import invoice_payload, make_extracted_invoice

DOCUMENT = Document(filename="inv.pdf", content=b"%PDF-1.7")


def response(text: str) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(parts=[types.Part(text=text)]))],
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=1800, candidates_token_count=400, thoughts_token_count=100
        ),
        model_version="gemini-test-001",
    )


def parts_sent(models: StubModels) -> list[types.Part]:
    return models.requests[0][0].parts or []


def quota_error() -> errors.ClientError:
    return errors.ClientError(429, {"error": {"code": 429, "message": "Resource exhausted"}})


class StubModels:
    def __init__(self, *outcomes: types.GenerateContentResponse | Exception) -> None:
        self._outcomes = deque(outcomes)
        self.requests: list[list[types.Content]] = []

    async def generate_content(
        self,
        *,
        model: str,
        contents: list[types.Content],
        config: types.GenerateContentConfig | None = None,
    ) -> types.GenerateContentResponse:
        self.requests.append(contents)
        outcome = self._outcomes.popleft()
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def reader(models: StubModels) -> GeminiReader:
    return GeminiReader(models, "gemini-3.5-flash-lite", retry_delay=0)


async def test_parses_the_structured_answer_and_counts_tokens() -> None:
    models = StubModels(response(invoice_payload().model_dump_json()))

    result = await reader(models).read(DOCUMENT)

    assert result.payload == invoice_payload()
    assert result.model_version == "gemini-test-001"
    assert result.usage == TokenUsage(input_tokens=1800, output_tokens=500)
    assert len(parts_sent(models)) == 1


async def test_sends_previous_answer_and_problems_when_repairing() -> None:
    models = StubModels(response('{"kind": "invoice"}'))
    issue = Issue.error("total_mismatch", "total", "subtotal plus tax is 1440.00, the invoice says 1400.00")
    feedback = Feedback(previous=make_extracted_invoice(total="1400.00"), issues=(issue,))

    await reader(models).read(DOCUMENT, feedback)

    instruction = parts_sent(models)[1].text
    assert instruction is not None
    assert "- total: subtotal plus tax is 1440.00, the invoice says 1400.00" in instruction
    assert '"total": "1400.00"' in instruction


async def test_retries_when_the_quota_is_exhausted() -> None:
    models = StubModels(quota_error(), response('{"kind": "other"}'))

    result = await reader(models).read(DOCUMENT)

    assert result.payload.kind is DocumentKind.OTHER
    assert len(models.requests) == 2


async def test_reports_the_model_as_unavailable_after_three_failures() -> None:
    models = StubModels(quota_error(), quota_error(), quota_error())

    with pytest.raises(ReaderUnavailable, match="429"):
        await reader(models).read(DOCUMENT)


async def test_reports_network_failures_as_unavailable() -> None:
    timeout = httpx2.ReadTimeout("timed out")
    models = StubModels(timeout, timeout, timeout)

    with pytest.raises(ReaderUnavailable, match="ReadTimeout"):
        await reader(models).read(DOCUMENT)


async def test_reports_an_answer_outside_the_schema_as_unavailable() -> None:
    models = StubModels(response('{"kind": "invoice", "invoice": {"line_items": "none"}}'))

    with pytest.raises(ReaderUnavailable, match="does not match the schema"):
        await reader(models).read(DOCUMENT)
