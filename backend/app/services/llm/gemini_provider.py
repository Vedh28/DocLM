"""Gemini strategy implementation."""

from __future__ import annotations

from collections.abc import AsyncIterator
import json
from typing import Any

from app.services.llm.base_provider import (
    BaseLLMProvider,
    LLMRequest,
    LLMResponse,
    LLMStreamChunk,
    LLMTool,
    ProviderConfig,
)
from app.services.llm.exceptions import LLMConfigurationError, LLMTransientError
from app.services.llm.retry import build_retrying


class GeminiProvider(BaseLLMProvider):
    """Strategy for the Gemini Generative Language API."""

    provider_name = "gemini"

    def __init__(self, config: ProviderConfig, client_factory=None) -> None:
        super().__init__(config=config, client_factory=client_factory)

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self._log_request(request)
        payload = self._build_payload(request, stream=False)
        response_data = await self._request_json(self._generate_path(request), payload)
        response = self._parse_response(response_data, request)
        self._log_response(response)
        return response

    async def stream(self, request: LLMRequest) -> AsyncIterator[LLMStreamChunk]:
        self._log_request(request)
        payload = self._build_payload(request, stream=True)
        async for chunk in self._stream_chunks(self._stream_path(request), payload, request):
            self._log_chunk(chunk)
            yield chunk

    def _headers(self) -> dict[str, str]:
        return {"Content-Type": "application/json", **self.config.extra_headers}

    def _generate_path(self, request: LLMRequest) -> str:
        return f"/v1beta/models/{self._resolved_model(request)}:generateContent"

    def _stream_path(self, request: LLMRequest) -> str:
        return f"/v1beta/models/{self._resolved_model(request)}:streamGenerateContent?alt=sse"

    def _build_payload(self, request: LLMRequest, *, stream: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "contents": self._build_contents(request.messages),
            "generationConfig": {
                "temperature": self._resolved_temperature(request),
                "topP": self._resolved_top_p(request),
                "maxOutputTokens": self._resolved_max_tokens(request),
            },
        }
        if request.system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": request.system_prompt}]}
        if request.tools:
            payload["tools"] = [{"functionDeclarations": [tool.to_dict()["function"] for tool in request.tools]}]
        if request.tool_choice is not None:
            payload["toolConfig"] = {"functionCallingConfig": {"mode": request.tool_choice}}
        if stream:
            payload["safetySettings"] = []
        return payload

    def _build_contents(self, messages: list) -> list[dict[str, Any]]:
        contents: list[dict[str, Any]] = []
        for message in messages:
            if message.role == "system":
                continue
            role = "model" if message.role == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": message.content}]})
        return contents

    async def _request_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.config.api_key:
            raise LLMConfigurationError("GEMINI_API_KEY is required")

        url = f"{path}?key={self.config.api_key}"
        async for attempt in build_retrying(
            self.config.max_retries,
            self.config.initial_backoff_seconds,
            self.config.max_backoff_seconds,
        ):
            with attempt:
                async with self._build_client(headers=self._headers()) as client:
                    response = await client.post(url, json=payload)
                    self._raise_for_status(response)
                    return self._safe_json(response)
        raise LLMTransientError("Gemini request failed after retries")

    async def _stream_chunks(
        self,
        path: str,
        payload: dict[str, Any],
        request: LLMRequest,
    ) -> AsyncIterator[LLMStreamChunk]:
        if not self.config.api_key:
            raise LLMConfigurationError("GEMINI_API_KEY is required")

        url = f"{path}&key={self.config.api_key}"
        async for attempt in build_retrying(
            self.config.max_retries,
            self.config.initial_backoff_seconds,
            self.config.max_backoff_seconds,
        ):
            with attempt:
                async with self._build_client(headers=self._headers()) as client:
                    async with client.stream("POST", url, json=payload) as response:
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
        raise LLMTransientError("Gemini stream failed after retries")

    def _parse_response(self, payload: dict[str, Any], request: LLMRequest) -> LLMResponse:
        candidates = payload.get("candidates") or []
        candidate = candidates[0] if candidates else {}
        content = candidate.get("content", {})
        parts = content.get("parts") or []
        text = "".join(part.get("text", "") for part in parts)
        tool_calls = []
        for part in parts:
            function_call = part.get("functionCall")
            if function_call:
                tool_calls.append(function_call)
        usage = self._usage_from_response(payload.get("usageMetadata"), text)
        return LLMResponse(
            provider=self.provider_name,
            model=self._resolved_model(request),
            text=text,
            usage=usage,
            tool_calls=tool_calls,
            raw=payload,
        )

    def _parse_stream_payload(self, payload: dict[str, Any], request: LLMRequest) -> LLMStreamChunk | None:
        candidates = payload.get("candidates") or []
        if not candidates:
            usage = self._usage_from_response(payload.get("usageMetadata"), "")
            return LLMStreamChunk(
                provider=self.provider_name,
                model=self._resolved_model(request),
                done=True,
                usage=usage,
                raw=payload,
            )
        candidate = candidates[0]
        content = candidate.get("content", {})
        parts = content.get("parts") or []
        text = "".join(part.get("text", "") for part in parts)
        tool_calls = []
        for part in parts:
            function_call = part.get("functionCall")
            if function_call:
                tool_calls.append(function_call)
        usage = self._usage_from_response(payload.get("usageMetadata"), text)
        return LLMStreamChunk(
            provider=self.provider_name,
            model=self._resolved_model(request),
            text=text,
            done=bool(candidate.get("finishReason")),
            usage=usage,
            tool_calls=tool_calls,
            raw=payload,
        )
