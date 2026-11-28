import hashlib
import json
import time
from collections import defaultdict
from pathlib import Path

from pydantic import BaseModel

from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.llm.document import Document
from invoice_agent.llm.prompts import PROMPT_VERSION
from invoice_agent.llm.reader import DocumentReader, Feedback, ReadResult, TokenUsage


class CachedRead(BaseModel):
    payload: ReadPayload
    model_version: str
    input_tokens: int
    output_tokens: int
    seconds: float


class CachingReader:
    def __init__(self, reader: DocumentReader, cache_dir: Path, model: str) -> None:
        self._reader = reader
        self._cache_dir = cache_dir
        self._model = model
        self._seconds: defaultdict[str, float] = defaultdict(float)
        self.misses = 0

    async def read(self, document: Document, feedback: Feedback | None = None) -> ReadResult:
        path = self._cache_dir / f"{self._key(document, feedback)}.json"
        if path.exists():
            cached = CachedRead.model_validate_json(path.read_text(encoding="utf-8"))
        else:
            self.misses += 1
            started = time.perf_counter()
            result = await self._reader.read(document, feedback)
            cached = CachedRead(
                payload=result.payload,
                model_version=result.model_version,
                input_tokens=result.usage.input_tokens,
                output_tokens=result.usage.output_tokens,
                seconds=time.perf_counter() - started,
            )
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(cached.model_dump_json(indent=2), encoding="utf-8")

        self._seconds[document.sha256] += cached.seconds
        usage = TokenUsage(cached.input_tokens, cached.output_tokens)
        return ReadResult(payload=cached.payload, model_version=cached.model_version, usage=usage)

    def seconds_for(self, document: Document) -> float:
        return self._seconds[document.sha256]

    def _key(self, document: Document, feedback: Feedback | None) -> str:
        attempt = "first"
        if feedback is not None:
            notes = json.dumps(
                [
                    feedback.previous.model_dump(mode="json"),
                    [issue.model_dump(mode="json") for issue in feedback.issues],
                ],
                sort_keys=True,
            )
            attempt = hashlib.sha256(notes.encode()).hexdigest()[:16]
        return f"{document.sha256[:16]}-{self._model}-{PROMPT_VERSION}-{attempt}"
