"""OpenAI strategy implementation."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import httpx
from app.services.llm.base_provider import (
    BaseLLMProvider,
    LLMRequest,
    LLMResponse,
    LLMStreamChunk,
    LLMUsage,
    ProviderConfig,
)
from app.services.llm.exceptions import LLMConfigurationError, LLMRateLimitError, LLMTransientError
from app.services.llm.retry import build_retrying


class OpenAIProvider(BaseLLMProvider):
    """Strategy for the OpenAI chat completions API."""

    provider_name = "openai"

    def __init__(self, config: ProviderConfig, client_factory=None) -> None:
        super().__init__(config=config, client_factory=client_factory)

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self._log_request(request)
        payload = self._build_payload(request, stream=False)
        response_data = await self._request_json("/v1/chat/completions", payload)
        response = self._parse_response(response_data, request)
        self._log_response(response)
        return response

    async def stream(self, request: LLMRequest) -> AsyncIterator[LLMStreamChunk]:
        self._log_request(request)
        payload = self._build_payload(request, stream=True)
        async for chunk in self._stream_chunks("/v1/chat/completions", payload, request):
            self._log_chunk(chunk)
            yield chunk

    def _build_payload(self, request: LLMRequest, *, stream: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self._resolved_model(request),
            "messages": self._combine_messages(request),
            "temperature": self._resolved_temperature(request),
            "top_p": self._resolved_top_p(request),
            "max_tokens": self._resolved_max_tokens(request),
            "stream": stream,
        }
        if request.tools:
            payload["tools"] = self._tool_dicts(request.tools)
        if request.tool_choice is not None:
            payload["tool_choice"] = request.tool_choice
        if stream:
            payload["stream_options"] = {"include_usage": True}
        return payload

    async def _request_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.config.api_key:
            raise LLMConfigurationError("OPENAI_API_KEY is required")

        async for attempt in build_retrying(
            self.config.max_retries,
            self.config.initial_backoff_seconds,
            self.config.max_backoff_seconds,
        ):
            with attempt:
                async with self._build_client(
                    headers={
                        "Authorization": f"Bearer {self.config.api_key}",
                        "Content-Type": "application/json",
                        **self.config.extra_headers,
                    }
                ) as client:
                    response = await client.post(path, json=payload)
                    self._raise_for_status(response)
                    return self._safe_json(response)
        raise LLMTransientError("OpenAI request failed after retries")

    async def _stream_chunks(
        self,
        path: str,
        payload: dict[str, Any],
        request: LLMRequest,
    ) -> AsyncIterator[LLMStreamChunk]:
        if not self.config.api_key:
            raise LLMConfigurationError("OPENAI_API_KEY is required")

        async for attempt in build_retrying(
            self.config.max_retries,
            self.config.initial_backoff_seconds,
            self.config.max_backoff_seconds,
        ):
            with attempt:
                async with self._build_client(
                    headers={
                        "Authorization": f"Bearer {self.config.api_key}",
                        "Content-Type": "application/json",
                        **self.config.extra_headers,
                    }
                ) as client:
                    async with client.stream("POST", path, json=payload) as response:
                        self._raise_for_status(response)
                        async for line in response.aiter_lines():
                            if not line or not line.startswith("data:"):
                                continue
                            data = line.removeprefix("data:").strip()
                            if data == "[DONE]":
                                yield LLMStreamChunk(provider=self.provider_name, model=self._resolved_model(request), done=True)
                                return
                            import json

                            payload_data = json.loads(data)
                            chunk = self._parse_stream_payload(payload_data, request)
                            if chunk is not None:
                                yield chunk
                        return
        raise LLMTransientError("OpenAI stream failed after retries")

    def _parse_response(self, payload: dict[str, Any], request: LLMRequest) -> LLMResponse:
        choices = payload.get("choices") or []
        choice = choices[0] if choices else {}
        message = choice.get("message", {})
        content = message.get("content") or ""
        tool_calls = message.get("tool_calls") or []
        usage = self._usage_from_response(payload.get("usage"), content)
        return LLMResponse(
            provider=self.provider_name,
            model=self._resolved_model(request),
            text=content,
            usage=usage,
            tool_calls=tool_calls,
            raw=payload,
        )

    def _parse_stream_payload(
        self,
        payload: dict[str, Any],
        request: LLMRequest,
    ) -> LLMStreamChunk | None:
        choices = payload.get("choices") or []
        if not choices:
            usage = self._usage_from_response(payload.get("usage"), "")
            return LLMStreamChunk(
                provider=self.provider_name,
                model=self._resolved_model(request),
                done=True,
                usage=usage,
                raw=payload,
            )
        delta = (choices[0] or {}).get("delta", {})
        text = delta.get("content") or ""
        tool_calls = delta.get("tool_calls") or []
        usage_payload = payload.get("usage")
        usage = self._usage_from_response(usage_payload, text) if usage_payload else None
        return LLMStreamChunk(
            provider=self.provider_name,
            model=self._resolved_model(request),
            text=text,
            done=bool(choices[0].get("finish_reason")) or bool(usage_payload),
            usage=usage,
            tool_calls=tool_calls,
            raw=payload,
        )
