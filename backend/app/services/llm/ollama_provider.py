"""Ollama strategy implementation."""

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
from app.services.llm.exceptions import LLMTransientError
from app.services.llm.retry import build_retrying


class OllamaProvider(BaseLLMProvider):
    """Strategy for local Ollama models."""

    provider_name = "ollama"

    def __init__(self, config: ProviderConfig, client_factory=None) -> None:
        super().__init__(config=config, client_factory=client_factory)

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self._log_request(request)
        payload = self._build_payload(request, stream=False)
        response_data = await self._request_json("/api/chat", payload)
        response = self._parse_response(response_data, request)
        self._log_response(response)
        return response

    async def stream(self, request: LLMRequest) -> AsyncIterator[LLMStreamChunk]:
        self._log_request(request)
        payload = self._build_payload(request, stream=True)
        async for chunk in self._stream_chunks("/api/chat", payload, request):
            self._log_chunk(chunk)
            yield chunk

    def _build_payload(self, request: LLMRequest, *, stream: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self._resolved_model(request),
            "messages": self._combine_messages(request),
            "stream": stream,
            "options": {
                "temperature": self._resolved_temperature(request),
                "top_p": self._resolved_top_p(request),
                "num_predict": self._resolved_max_tokens(request),
            },
        }
        if request.tools:
            payload["tools"] = self._tool_dicts(request.tools)
        if request.tool_choice is not None:
            payload["tool_choice"] = request.tool_choice
        return payload

    async def _request_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        async for attempt in build_retrying(
            self.config.max_retries,
            self.config.initial_backoff_seconds,
            self.config.max_backoff_seconds,
        ):
            with attempt:
                async with self._build_client(headers=self.config.extra_headers) as client:
                    response = await client.post(path, json=payload)
                    self._raise_for_status(response)
                    return self._safe_json(response)
        raise LLMTransientError("Ollama request failed after retries")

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
                async with self._build_client(headers=self.config.extra_headers) as client:
                    async with client.stream("POST", path, json=payload) as response:
                        self._raise_for_status(response)
                        async for line in response.aiter_lines():
                            if not line:
                                continue
                            payload_data = json.loads(line)
                            chunk = self._parse_stream_payload(payload_data, request)
                            if chunk is not None:
                                yield chunk
                        return
        raise LLMTransientError("Ollama stream failed after retries")

    def _parse_response(self, payload: dict[str, Any], request: LLMRequest) -> LLMResponse:
        message = payload.get("message") or {}
        text = message.get("content") or ""
        tool_calls = message.get("tool_calls") or []
        usage = self._usage_from_response(
            {
                "prompt_eval_count": payload.get("prompt_eval_count"),
                "eval_count": payload.get("eval_count"),
            },
            text,
        )
        return LLMResponse(
            provider=self.provider_name,
            model=self._resolved_model(request),
            text=text,
            usage=usage,
            tool_calls=tool_calls,
            raw=payload,
        )

    def _parse_stream_payload(self, payload: dict[str, Any], request: LLMRequest) -> LLMStreamChunk | None:
        message = payload.get("message") or {}
        text = message.get("content") or ""
        tool_calls = message.get("tool_calls") or []
        if payload.get("done"):
            usage = self._usage_from_response(
                {
                    "prompt_eval_count": payload.get("prompt_eval_count"),
                    "eval_count": payload.get("eval_count"),
                },
                text,
            )
            return LLMStreamChunk(
                provider=self.provider_name,
                model=self._resolved_model(request),
                text=text,
                done=True,
                usage=usage,
                tool_calls=tool_calls,
                raw=payload,
            )
        return LLMStreamChunk(
            provider=self.provider_name,
            model=self._resolved_model(request),
            text=text,
            done=False,
            tool_calls=tool_calls,
            raw=payload,
        )
