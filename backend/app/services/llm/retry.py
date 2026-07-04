"""Retry helpers for provider requests."""

from __future__ import annotations

from typing import TypeVar

import httpx
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.services.llm.exceptions import LLMRateLimitError, LLMTimeoutError, LLMTransientError

def build_retrying(max_retries: int, initial_backoff_seconds: float, max_backoff_seconds: float) -> AsyncRetrying:
    """Build a retry policy with exponential backoff."""

    return AsyncRetrying(
        reraise=True,
        stop=stop_after_attempt(max_retries),
        wait=wait_exponential(
            multiplier=initial_backoff_seconds,
            min=initial_backoff_seconds,
            max=max_backoff_seconds,
        ),
        retry=retry_if_exception_type(
            (
                httpx.TimeoutException,
                httpx.NetworkError,
                LLMTimeoutError,
                LLMTransientError,
                LLMRateLimitError,
            )
        ),
    )
