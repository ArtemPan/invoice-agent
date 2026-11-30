from typing import Protocol

import httpx2
from google import genai
from google.genai import errors, types

from invoice_agent.config import Settings
from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.llm.document import Document
from invoice_agent.llm.errors import ReaderUnavailable
from invoice_agent.llm.prompts import load_prompt, repair_prompt
from invoice_agent.llm.reader import Feedback, ReadResult, TokenUsage
from invoice_agent.llm.retry import with_retry

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}


class GenerativeModels(Protocol):
    async def generate_content(
        self,
        *,
        model: str,
        contents: list[types.Content],
        config: types.GenerateContentConfig | None = None,
    ) -> types.GenerateContentResponse: ...


class GeminiReader:
    def __init__(self, models: GenerativeModels, model: str, retry_delay: float = 1.0) -> None:
        self._models = models
        self._model = model
        self._retry_delay = retry_delay
        self._config = types.GenerateContentConfig(
            system_instruction=load_prompt("read"),
            response_mime_type="application/json",
            response_json_schema=ReadPayload.model_json_schema(),
            temperature=0,
        )

    async def read(self, document: Document, feedback: Feedback | None = None) -> ReadResult:
        parts = [types.Part.from_bytes(data=document.content, mime_type="application/pdf")]
        if feedback is not None:
            parts.append(types.Part.from_text(text=_repair_instruction(feedback)))
        contents = [types.Content(role="user", parts=parts)]

        try:
            response = await with_retry(
                lambda: self._models.generate_content(model=self._model, contents=contents, config=self._config),
                is_retryable=is_retryable,
                base_delay=self._retry_delay,
            )
        except errors.APIError as error:
            raise ReaderUnavailable(f"Gemini returned {error.code}: {error.message}") from error
        except httpx2.TransportError as error:
            raise ReaderUnavailable(f"Gemini could not be reached: {type(error).__name__}") from error

        return ReadResult(
            payload=_parse(response),
            model_version=response.model_version or self._model,
            usage=usage_of(response),
        )


def gemini_models(settings: Settings) -> GenerativeModels:
    client = genai.Client(
        api_key=settings.gemini_api_key.get_secret_value(),
        http_options=types.HttpOptions(timeout=settings.gemini_timeout_seconds * 1000),
    )
    return client.aio.models


def create_gemini_reader(settings: Settings) -> GeminiReader:
    return GeminiReader(gemini_models(settings), settings.gemini_model)


def _repair_instruction(feedback: Feedback) -> str:
    issues = [f"{issue.field}: {issue.message}" for issue in feedback.issues]
    return repair_prompt(feedback.previous.model_dump_json(indent=2, exclude_none=True), issues)


def is_retryable(error: Exception) -> bool:
    if isinstance(error, httpx2.TransportError):
        return True
    return isinstance(error, errors.APIError) and error.code in RETRYABLE_STATUS_CODES


def _parse(response: types.GenerateContentResponse) -> ReadPayload:
    if not response.text:
        raise ReaderUnavailable("Gemini returned an empty response")
    try:
        return ReadPayload.model_validate_json(response.text)
    except ValueError as error:
        raise ReaderUnavailable("Gemini returned JSON that does not match the schema") from error


def usage_of(response: types.GenerateContentResponse) -> TokenUsage:
    metadata = response.usage_metadata
    if metadata is None:
        return TokenUsage()
    output = (metadata.candidates_token_count or 0) + (metadata.thoughts_token_count or 0)
    return TokenUsage(input_tokens=metadata.prompt_token_count or 0, output_tokens=output)
