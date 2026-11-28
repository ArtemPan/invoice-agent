from dataclasses import dataclass
from typing import Protocol, Self

from invoice_agent.extraction.schema import ExtractedInvoice, ReadPayload
from invoice_agent.invoices.issues import Issue
from invoice_agent.llm.document import Document


@dataclass(frozen=True)
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0

    def __add__(self, other: Self) -> Self:
        return type(self)(self.input_tokens + other.input_tokens, self.output_tokens + other.output_tokens)


@dataclass(frozen=True)
class ReadResult:
    payload: ReadPayload
    model_version: str
    usage: TokenUsage


@dataclass(frozen=True)
class Feedback:
    previous: ExtractedInvoice
    issues: tuple[Issue, ...]


class DocumentReader(Protocol):
    async def read(self, document: Document, feedback: Feedback | None = None) -> ReadResult: ...
