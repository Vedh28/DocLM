"""Claude strategy implementation."""

from __future__ import annotations

from collections.abc import AsyncIterator
import json
from typing import Any

from app.services.llm.base_provider import (
    BaseLLMProvider,
    LLMRequest,
    LLMResponse,
    LLMStreamChunk,
    ProviderConfig,
)
from app.services.llm.exceptions import LLMConfigurationError, LLMTransientError
from app.services.llm.retry import build_retrying


class ClaudeProvider(BaseLLMProvider):
    """Strategy for Anthropic Claude."""

    provider_name = "claude"

    def __init__(self, config: ProviderConfig, client_factory=None) -> None:
        super().__init__(config=config, client_factory=client_factory)

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self._log_request(request)
        payload = self._build_payload(request, stream=False)
        response_data = await self._request_json("/v1/messages", payload)
        response = self._parse_response(response_data, request)
        self._log_response(response)
        return response

    async def stream(self, request: LLMRequest) -> AsyncIterator[LLMStreamChunk]:
        self._log_request(request)
        payload = self._build_payload(request, stream=True)
        async for chunk in self._stream_chunks("/v1/messages", payload, request):
            self._log_chunk(chunk)
            yield chunk

    def _headers(self) -> dict[str, str]:
        if not self.config.api_key:
            raise LLMConfigurationError("CLAUDE_API_KEY is required")
        return {
            "x-api-key": self.config.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
            **self.config.extra_headers,
        }

    def _build_payload(self, request: LLMRequest, *, stream: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self._resolved_model(request),
            "max_tokens": self._resolved_max_tokens(request),
            "temperature": self._resolved_temperature(request),
            "top_p": self._resolved_top_p(request),
            "messages": self._build_messages(request.messages),
            "stream": stream,
        }
        if request.system_prompt:
            payload["system"] = request.system_prompt
        if request.tools:
            payload["tools"] = [tool.to_dict()["function"] for tool in request.tools]
        if request.tool_choice is not None:
            payload["tool_choice"] = request.tool_choice
        return payload

    def _build_messages(self, messages) -> list[dict[str, Any]]:
        content: list[dict[str, Any]] = []
        for message in messages:
            if message.role == "system":
                continue
            if message.role == "assistant":
                content.append({"role": "assistant", "content": message.content})
            elif message.role == "tool":
                content.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": message.tool_call_id or "",
                                "content": message.content,
                            }
                        ],
                    }
                )
            else:
                content.append({"role": "user", "content": message.content})
        return content

    async def _request_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        async for attempt in build_retrying(
            self.config.max_retries,
            self.config.initial_backoff_seconds,
            self.config.max_backoff_seconds,
        ):
            with attempt:
                async with self._build_client(headers=self._headers()) as client:
                    response = await client.post(path, json=payload)
                    self._raise_for_status(response)
                    return self._safe_json(response)
        raise LLMTransientError("Claude request failed after retries")

    async def _stream_chunks(
        self,
        path: str,
        payload: dict[str, Any],
        request: LLMRequest,
    ) -> AsyncIterator[LLMStreamChunk]:
        async for attempt in build_retrying(
            self.config.max_retries,
            self.config.initial_backoff_seconds,
            self.config.max_backoff_seconds,
        ):
            with attempt:
                async with self._build_client(headers=self._headers()) as client:
                    async with client.stream("POST", path, json=payload) as response:
                        self._raise_for_status(response)
                        async for line in response.aiter_lines():
                            if not line or not line.startswith("data:"):
                                continue
                            data = line.removeprefix("data:").strip()
                            if data == "[DONE]":
                                yield LLMStreamChunk(provider=self.provider_name, model=self._resolved_model(request), done=True)
                                return
                            payload_data = json.loads(data)
                            chunk = self._parse_stream_payload(payload_data, request)
                            if chunk is not None:
                                yield chunk
                        return
        raise LLMTransientError("Claude stream failed after retries")

    def _parse_response(self, payload: dict[str, Any], request: LLMRequest) -> LLMResponse:
        content = payload.get("content") or []
        text_parts = [part.get("text", "") for part in content if isinstance(part, dict)]
        tool_calls = [part for part in content if isinstance(part, dict) and part.get("type") == "tool_use"]
        text = "".join(text_parts)
        usage = self._usage_from_response(payload.get("usage"), text)
        return LLMResponse(
            provider=self.provider_name,
            model=self._resolved_model(request),
            text=text,
            usage=usage,
            tool_calls=tool_calls,
            raw=payload,
        )

    def _parse_stream_payload(self, payload: dict[str, Any], request: LLMRequest) -> LLMStreamChunk | None:
        event_type = payload.get("type")
        if event_type == "message_stop":
            usage = self._usage_from_response(payload.get("usage"), "")
            return LLMStreamChunk(
                provider=self.provider_name,
                model=self._resolved_model(request),
                done=True,
                usage=usage,
                raw=payload,
            )
        if event_type == "content_block_delta":
            delta = payload.get("delta", {})
            text = delta.get("text", "")
            return LLMStreamChunk(
                provider=self.provider_name,
                model=self._resolved_model(request),
                text=text,
                done=False,
                raw=payload,
            )
        if event_type == "content_block_stop":
            return LLMStreamChunk(provider=self.provider_name, model=self._resolved_model(request), done=False, raw=payload)
        return None
