from collections.abc import Sequence

import httpx2
from google.genai import errors, types

from invoice_agent.chat.errors import ChatUnavailable
from invoice_agent.chat.model import Message, ModelReply, ToolCall, ToolResult, ToolSpec
from invoice_agent.llm.gemini import GenerativeModels, is_retryable, usage_of
from invoice_agent.llm.retry import with_retry

ROLES = {"user": "user", "assistant": "model"}


def text_content(message: Message) -> types.Content:
    return types.Content(role=ROLES[message.role], parts=[types.Part.from_text(text=message.text)])


def declaration(tool: ToolSpec) -> types.FunctionDeclaration:
    return types.FunctionDeclaration(
        name=tool.name, description=tool.description, parameters_json_schema=tool.parameters
    )


def calls_in(response: types.GenerateContentResponse) -> tuple[ToolCall, ...]:
    return tuple(ToolCall(call.id, call.name or "", dict(call.args or {})) for call in response.function_calls or [])


def text_in(content: types.Content | None) -> str:
    if content is None or not content.parts:
        return ""
    return "".join(part.text for part in content.parts if part.text and not part.thought)


class GeminiChatSession:
    def __init__(
        self,
        models: GenerativeModels,
        model: str,
        config: types.GenerateContentConfig,
        contents: list[types.Content],
        retry_delay: float,
    ) -> None:
        self._models = models
        self._model = model
        self._config = config
        self._contents = contents
        self._retry_delay = retry_delay

    async def reply(self) -> ModelReply:
        try:
            response = await with_retry(
                lambda: self._models.generate_content(
                    model=self._model, contents=list(self._contents), config=self._config
                ),
                is_retryable=is_retryable,
                base_delay=self._retry_delay,
            )
        except (errors.APIError, httpx2.TransportError) as error:
            raise ChatUnavailable() from error

        content = response.candidates[0].content if response.candidates else None
        if content is not None:
            self._contents.append(content)
        calls = calls_in(response)
        return ModelReply(text="" if calls else text_in(content), calls=calls, usage=usage_of(response))

    def add_results(self, results: Sequence[ToolResult]) -> None:
        parts = [
            types.Part(
                function_response=types.FunctionResponse(
                    id=result.call.id, name=result.call.name, response=result.result
                )
            )
            for result in results
        ]
        self._contents.append(types.Content(role="user", parts=parts))


class GeminiChatModel:
    def __init__(self, models: GenerativeModels, model: str, retry_delay: float = 1.0) -> None:
        self._models = models
        self._model = model
        self._retry_delay = retry_delay

    def open(self, *, instructions: str, tools: Sequence[ToolSpec], history: Sequence[Message]) -> GeminiChatSession:
        config = types.GenerateContentConfig(
            system_instruction=instructions,
            tools=[types.Tool(function_declarations=[declaration(tool) for tool in tools])],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            temperature=0,
        )
        contents = [text_content(message) for message in history]
        return GeminiChatSession(self._models, self._model, config, contents, self._retry_delay)
