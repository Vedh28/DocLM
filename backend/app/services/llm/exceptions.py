"""Provider-specific exceptions."""

from __future__ import annotations


class LLMProviderError(RuntimeError):
    """Base error raised by LLM providers."""


class LLMConfigurationError(LLMProviderError):
    """Raised when provider configuration is missing or invalid."""


class LLMAuthenticationError(LLMProviderError):
    """Raised when provider credentials are rejected."""


class LLMRateLimitError(LLMProviderError):
    """Raised when a provider responds with rate limiting."""


class LLMTimeoutError(LLMProviderError):
    """Raised when a provider request times out."""


class LLMTransientError(LLMProviderError):
    """Raised for transient failures that should be retried."""


class LLMResponseError(LLMProviderError):
    """Raised when a provider returns an unexpected response payload."""

