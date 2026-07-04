"""Factory for building provider strategies from environment settings."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import httpx

from app.core.config import Settings
from app.services.llm.base_provider import ProviderConfig
from app.services.llm.claude_provider import ClaudeProvider
from app.services.llm.gemini_provider import GeminiProvider
from app.services.llm.groq_provider import GroqProvider
from app.services.llm.openai_provider import OpenAIProvider
from app.services.llm.ollama_provider import OllamaProvider


@dataclass(slots=True)
class ProviderSummary:
    """UI-friendly provider metadata."""

    name: str
    model: str
    base_url: str
    enabled: bool


class ProviderFactory:
    """Construct and cache provider strategies."""

    def __init__(
        self,
        settings: Settings,
        client_factory: Callable[[ProviderConfig, dict[str, str]], httpx.AsyncClient] | None = None,
    ) -> None:
        self.settings = settings
        self._client_factory = client_factory
        self._providers = self._build_providers()

    def get(self, provider_name: str):
        if provider_name not in self._providers:
            raise ValueError(f"Unsupported provider: {provider_name}")
        return self._providers[provider_name]

    def default(self):
        return self.get(self.settings.default_llm_provider)

    def list_providers(self) -> list[str]:
        return sorted(self._providers.keys())

    def summary(self) -> list[ProviderSummary]:
        return [
            ProviderSummary(
                name=name,
                model=provider.config.default_model,
                base_url=provider.config.base_url,
                enabled=True,
            )
            for name, provider in self._providers.items()
        ]

    def _build_providers(self):
        client_factory = self._client_factory or self._make_client
        return {
            "openai": OpenAIProvider(
                self._provider_config(
                    name="openai",
                    api_key=self.settings.openai_api_key,
                    base_url=self.settings.openai_base_url,
                    default_model=self.settings.openai_default_model,
                    timeout_seconds=self.settings.openai_timeout_seconds,
                    max_retries=self.settings.openai_max_retries,
                    temperature=self.settings.openai_temperature,
                    top_p=self.settings.openai_top_p,
                    max_tokens=self.settings.openai_max_tokens,
                    prompt_cost_per_1k_tokens=self.settings.openai_prompt_cost_per_1k_tokens,
                    completion_cost_per_1k_tokens=self.settings.openai_completion_cost_per_1k_tokens,
                ),
                client_factory=client_factory,
            ),
            "gemini": GeminiProvider(
                self._provider_config(
                    name="gemini",
                    api_key=self.settings.gemini_api_key,
                    base_url=self.settings.gemini_base_url,
                    default_model=self.settings.gemini_default_model,
                    timeout_seconds=self.settings.gemini_timeout_seconds,
                    max_retries=self.settings.gemini_max_retries,
                    temperature=self.settings.gemini_temperature,
                    top_p=self.settings.gemini_top_p,
                    max_tokens=self.settings.gemini_max_tokens,
                    prompt_cost_per_1k_tokens=self.settings.gemini_prompt_cost_per_1k_tokens,
                    completion_cost_per_1k_tokens=self.settings.gemini_completion_cost_per_1k_tokens,
                ),
                client_factory=client_factory,
            ),
            "claude": ClaudeProvider(
                self._provider_config(
                    name="claude",
                    api_key=self.settings.claude_api_key,
                    base_url=self.settings.claude_base_url,
                    default_model=self.settings.claude_default_model,
                    timeout_seconds=self.settings.claude_timeout_seconds,
                    max_retries=self.settings.claude_max_retries,
                    temperature=self.settings.claude_temperature,
                    top_p=self.settings.claude_top_p,
                    max_tokens=self.settings.claude_max_tokens,
                    prompt_cost_per_1k_tokens=self.settings.claude_prompt_cost_per_1k_tokens,
                    completion_cost_per_1k_tokens=self.settings.claude_completion_cost_per_1k_tokens,
                ),
                client_factory=client_factory,
            ),
            "ollama": OllamaProvider(
                self._provider_config(
                    name="ollama",
                    api_key=None,
                    base_url=self.settings.ollama_base_url,
                    default_model=self.settings.ollama_default_model,
                    timeout_seconds=self.settings.ollama_timeout_seconds,
                    max_retries=self.settings.ollama_max_retries,
                    temperature=self.settings.ollama_temperature,
                    top_p=self.settings.ollama_top_p,
                    max_tokens=self.settings.ollama_max_tokens,
                    prompt_cost_per_1k_tokens=self.settings.ollama_prompt_cost_per_1k_tokens,
                    completion_cost_per_1k_tokens=self.settings.ollama_completion_cost_per_1k_tokens,
                ),
                client_factory=client_factory,
            ),
            "groq": GroqProvider(
                self._provider_config(
                    name="groq",
                    api_key=self.settings.groq_api_key,
                    base_url=self.settings.groq_base_url,
                    default_model=self.settings.groq_default_model,
                    timeout_seconds=self.settings.groq_timeout_seconds,
                    max_retries=self.settings.groq_max_retries,
                    temperature=self.settings.groq_temperature,
                    top_p=self.settings.groq_top_p,
                    max_tokens=self.settings.groq_max_tokens,
                    prompt_cost_per_1k_tokens=self.settings.groq_prompt_cost_per_1k_tokens,
                    completion_cost_per_1k_tokens=self.settings.groq_completion_cost_per_1k_tokens,
                ),
                client_factory=client_factory,
            ),
        }

    def _provider_config(
        self,
        *,
        name: str,
        api_key: str | None,
        base_url: str,
        default_model: str,
        timeout_seconds: float,
        max_retries: int,
        temperature: float,
        top_p: float,
        max_tokens: int,
        prompt_cost_per_1k_tokens: float,
        completion_cost_per_1k_tokens: float,
    ) -> ProviderConfig:
        return ProviderConfig(
            name=name,
            api_key=api_key,
            base_url=base_url,
            default_model=default_model,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            prompt_cost_per_1k_tokens=prompt_cost_per_1k_tokens,
            completion_cost_per_1k_tokens=completion_cost_per_1k_tokens,
        )

    def _make_client(self, config: ProviderConfig, headers: dict[str, str]) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=config.base_url, timeout=config.timeout_seconds, headers=headers)
