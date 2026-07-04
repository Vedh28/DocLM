"""Common LLM provider contract and shared request/response models."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx

from app.services.llm.exceptions import LLMAuthenticationError, LLMRateLimitError, LLMResponseError, LLMTransientError

LLMRole = Literal["system", "user", "assistant", "tool"]


@dataclass(slots=True)
class LLMMessage:
    """Single message in a conversation."""

    role: LLMRole
    content: str
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a serializable message representation."""

        payload: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.name:
            payload["name"] = self.name
        if self.tool_call_id:
            payload["tool_call_id"] = self.tool_call_id
        if self.tool_calls:
            payload["tool_calls"] = self.tool_calls
        return payload


@dataclass(slots=True)
class LLMTool:
    """Function or tool definition forwarded to the model provider."""

    name: str
    description: str
    parameters: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass(slots=True)
class LLMUsage:
    """Token and cost metadata returned by providers."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0

    @classmethod
    def from_counts(
        cls,
        prompt_tokens: int,
        completion_tokens: int,
        prompt_cost_per_1k: float,
        completion_cost_per_1k: float,
    ) -> "LLMUsage":
        total_tokens = prompt_tokens + completion_tokens
        estimated_cost = (prompt_tokens / 1000.0) * prompt_cost_per_1k
        estimated_cost += (completion_tokens / 1000.0) * completion_cost_per_1k
        return cls(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            estimated_cost_usd=round(estimated_cost, 6),
        )


@dataclass(slots=True)
class LLMRequest:
    """Unified request model used by all strategies."""

    model: str
    messages: list[LLMMessage]
    system_prompt: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    top_p: float | None = None
    tools: list[LLMTool] = field(default_factory=list)
    tool_choice: dict[str, Any] | str | None = None
    stream: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class LLMResponse:
    """Final non-streaming response."""

    provider: str
    model: str
    text: str
    usage: LLMUsage | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class LLMStreamChunk:
    """Streaming response chunk."""

    provider: str
    model: str
    text: str = ""
    done: bool = False
    usage: LLMUsage | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ProviderConfig:
    """Configuration for a provider strategy."""

    name: str
    api_key: str | None
    base_url: str
    default_model: str
    timeout_seconds: float = 30.0
    max_retries: int = 3
    initial_backoff_seconds: float = 0.5
    max_backoff_seconds: float = 8.0
    temperature: float = 0.2
    top_p: float = 1.0
    max_tokens: int = 1024
    prompt_cost_per_1k_tokens: float = 0.0
    completion_cost_per_1k_tokens: float = 0.0
    extra_headers: dict[str, str] = field(default_factory=dict)


def _approximate_usage_from_text(
    text: str,
    prompt_cost_per_1k: float,
    completion_cost_per_1k: float,
) -> LLMUsage:
    prompt_tokens = max(1, len(text.split()))
    completion_tokens = max(1, len(text.split()))
    return LLMUsage.from_counts(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        prompt_cost_per_1k=prompt_cost_per_1k,
        completion_cost_per_1k=completion_cost_per_1k,
    )


class BaseLLMProvider(ABC):
    """Abstract strategy for a large language model provider."""

    provider_name: str

    def __init__(
        self,
        config: ProviderConfig,
        client_factory: Callable[[ProviderConfig, dict[str, str]], httpx.AsyncClient] | None = None,
    ) -> None:
        self.config = config
        self._client_factory = client_factory

    @abstractmethod
    async def generate(self, request: LLMRequest) -> LLMResponse:
        """Return a final response without streaming."""

    @abstractmethod
    async def stream(self, request: LLMRequest) -> AsyncIterator[LLMStreamChunk]:
        """Stream response chunks from the provider."""

    def _resolved_model(self, request: LLMRequest) -> str:
        return request.model or self.config.default_model

    def _resolved_temperature(self, request: LLMRequest) -> float:
        return self.config.temperature if request.temperature is None else request.temperature

    def _resolved_top_p(self, request: LLMRequest) -> float:
        return self.config.top_p if request.top_p is None else request.top_p

    def _resolved_max_tokens(self, request: LLMRequest) -> int:
        return self.config.max_tokens if request.max_tokens is None else request.max_tokens

    def _usage_from_response(
        self,
        usage_payload: dict[str, Any] | None,
        text: str,
    ) -> LLMUsage:
        if not usage_payload:
            return _approximate_usage_from_text(
                text,
                self.config.prompt_cost_per_1k_tokens,
                self.config.completion_cost_per_1k_tokens,
            )

        prompt_tokens = int(
            usage_payload.get("prompt_tokens")
            or usage_payload.get("input_tokens")
            or usage_payload.get("promptTokenCount")
            or usage_payload.get("prompt_eval_count")
            or 0
        )
        completion_tokens = int(
            usage_payload.get("completion_tokens")
            or usage_payload.get("output_tokens")
            or usage_payload.get("candidatesTokenCount")
            or usage_payload.get("eval_count")
            or 0
        )
        if prompt_tokens == 0 and completion_tokens == 0:
            return _approximate_usage_from_text(
                text,
                self.config.prompt_cost_per_1k_tokens,
                self.config.completion_cost_per_1k_tokens,
            )
        return LLMUsage.from_counts(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            prompt_cost_per_1k=self.config.prompt_cost_per_1k_tokens,
            completion_cost_per_1k=self.config.completion_cost_per_1k_tokens,
        )

    def _raise_for_status(self, response: httpx.Response) -> None:
        if response.status_code < 400:
            return

        detail = self._safe_json(response)
        message = detail.get("error", {}).get("message") if isinstance(detail, dict) else response.text
        if response.status_code in {401, 403}:
            raise LLMAuthenticationError(message or "Authentication failed")
        if response.status_code == 408 or response.status_code >= 500:
            raise LLMTransientError(message or f"Transient provider failure ({response.status_code})")
        if response.status_code == 429:
            raise LLMRateLimitError(message or "Rate limit exceeded")
        raise LLMResponseError(message or f"Provider returned HTTP {response.status_code}")

    def _safe_json(self, response: httpx.Response) -> dict[str, Any]:
        try:
            payload = response.json()
            return payload if isinstance(payload, dict) else {"data": payload}
        except ValueError:
            return {"text": response.text}

    def _build_client(self, *, headers: dict[str, str]) -> httpx.AsyncClient:
        if self._client_factory is not None:
            return self._client_factory(self.config, headers)
        timeout = httpx.Timeout(self.config.timeout_seconds)
        return httpx.AsyncClient(
            base_url=self.config.base_url,
            timeout=timeout,
            headers=headers,
        )

    def _combine_messages(self, request: LLMRequest) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.extend(message.to_dict() for message in request.messages)
        return messages

    def _tool_dicts(self, tools: Sequence[LLMTool]) -> list[dict[str, Any]]:
        return [tool.to_dict() for tool in tools]

    def _log_request(self, request: LLMRequest) -> None:
        import logging

        logging.getLogger(__name__).info(
            "llm.request provider=%s model=%s stream=%s messages=%s",
            self.provider_name,
            request.model,
            request.stream,
            len(request.messages),
        )

    def _log_response(self, response: LLMResponse) -> None:
        import logging

        logging.getLogger(__name__).info(
            "llm.response provider=%s model=%s tokens=%s cost=%.6f",
            response.provider,
            response.model,
            response.usage.total_tokens if response.usage else 0,
            response.usage.estimated_cost_usd if response.usage else 0.0,
        )

    def _log_chunk(self, chunk: LLMStreamChunk) -> None:
        import logging

        logging.getLogger(__name__).debug(
            "llm.chunk provider=%s model=%s done=%s text_len=%s",
            chunk.provider,
            chunk.model,
            chunk.done,
            len(chunk.text),
        )
