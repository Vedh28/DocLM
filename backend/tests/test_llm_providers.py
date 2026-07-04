from __future__ import annotations

import asyncio
import json
from collections.abc import Callable

import httpx
import pytest

from app.core.config import Settings
from app.services.llm.base_provider import LLMMessage, LLMRequest, LLMTool, ProviderConfig
from app.services.llm.claude_provider import ClaudeProvider
from app.services.llm.gemini_provider import GeminiProvider
from app.services.llm.ollama_provider import OllamaProvider
from app.services.llm.openai_provider import OpenAIProvider
from app.services.llm.provider_factory import ProviderFactory


def make_client_factory(
    handler: Callable[[httpx.Request], httpx.Response],
) -> Callable[[ProviderConfig, dict[str, str]], httpx.AsyncClient]:
    transport = httpx.MockTransport(handler)

    def factory(config: ProviderConfig, headers: dict[str, str]) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=config.base_url, transport=transport, headers=headers)

    return factory


def test_provider_factory_exposes_all_providers() -> None:
    factory = ProviderFactory(Settings())
    assert factory.list_providers() == ["claude", "gemini", "ollama", "openai"]
    assert factory.default().provider_name == "openai"


def test_openai_generate_retries_and_supports_history_and_tools() -> None:
    async def scenario() -> None:
        calls: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            if len(calls) == 1:
                return httpx.Response(429, json={"error": {"message": "rate limited"}}, request=request)

            body = json.loads(request.content.decode())
            assert body["model"] == "gpt-4o-mini"
            assert body["temperature"] == pytest.approx(0.3)
            assert body["top_p"] == pytest.approx(0.9)
            assert body["max_tokens"] == 128
            assert body["messages"][0]["role"] == "system"
            assert body["messages"][1]["content"] == "Hello"
            assert body["tools"][0]["function"]["name"] == "search_docs"
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": "Final answer", "tool_calls": []}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                },
                request=request,
            )

        provider = OpenAIProvider(
            ProviderConfig(
                name="openai",
                api_key="test-key",
                base_url="https://api.openai.com",
                default_model="gpt-4o-mini",
                max_retries=2,
                prompt_cost_per_1k_tokens=0.01,
                completion_cost_per_1k_tokens=0.02,
            ),
            client_factory=make_client_factory(handler),
        )

        response = await provider.generate(
            LLMRequest(
                model="gpt-4o-mini",
                system_prompt="You are helpful.",
                messages=[LLMMessage(role="user", content="Hello")],
                temperature=0.3,
                top_p=0.9,
                max_tokens=128,
                tools=[LLMTool(name="search_docs", description="Search docs", parameters={"type": "object"})],
            )
        )

        assert len(calls) == 2
        assert response.text == "Final answer"
        assert response.usage is not None
        assert response.usage.prompt_tokens == 10
        assert response.usage.completion_tokens == 5
        assert response.usage.estimated_cost_usd > 0

    asyncio.run(scenario())


def test_gemini_generate_parses_text() -> None:
    async def scenario() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content.decode())
            assert body["systemInstruction"]["parts"][0]["text"] == "System prompt"
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {
                            "content": {"parts": [{"text": "Gemini says hi"}]},
                            "finishReason": "STOP",
                        }
                    ],
                    "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 8},
                },
                request=request,
            )

        provider = GeminiProvider(
            ProviderConfig(
                name="gemini",
                api_key="test-key",
                base_url="https://generativelanguage.googleapis.com",
                default_model="gemini-2.5-flash",
            ),
            client_factory=make_client_factory(handler),
        )

        response = await provider.generate(
            LLMRequest(
                model="gemini-2.5-flash",
                system_prompt="System prompt",
                messages=[LLMMessage(role="user", content="Hello")],
            )
        )

        assert response.text == "Gemini says hi"
        assert response.usage is not None
        assert response.usage.total_tokens == 20

    asyncio.run(scenario())


def test_claude_generate_parses_text() -> None:
    async def scenario() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content.decode())
            assert body["system"] == "System prompt"
            assert body["messages"][0]["role"] == "user"
            return httpx.Response(
                200,
                json={
                    "content": [{"type": "text", "text": "Claude response"}],
                    "usage": {"input_tokens": 7, "output_tokens": 4},
                },
                request=request,
            )

        provider = ClaudeProvider(
            ProviderConfig(
                name="claude",
                api_key="test-key",
                base_url="https://api.anthropic.com",
                default_model="claude-3-5-sonnet-latest",
            ),
            client_factory=make_client_factory(handler),
        )

        response = await provider.generate(
            LLMRequest(
                model="claude-3-5-sonnet-latest",
                system_prompt="System prompt",
                messages=[LLMMessage(role="user", content="Hello")],
            )
        )

        assert response.text == "Claude response"
        assert response.usage is not None
        assert response.usage.total_tokens == 11

    asyncio.run(scenario())


def test_ollama_stream_yields_chunks_and_final_usage() -> None:
    async def scenario() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content.decode())
            assert body["options"]["num_predict"] == 64
            stream = (
                '{"message":{"content":"Hello "}}\n'
                '{"message":{"content":"world"},"done":true,"prompt_eval_count":9,"eval_count":3}\n'
            )
            return httpx.Response(200, text=stream, request=request)

        provider = OllamaProvider(
            ProviderConfig(
                name="ollama",
                api_key=None,
                base_url="http://localhost:11434",
                default_model="llama3.1",
                max_tokens=64,
            ),
            client_factory=make_client_factory(handler),
        )

        chunks = []
        async for chunk in provider.stream(
            LLMRequest(
                model="llama3.1",
                messages=[LLMMessage(role="user", content="Hello")],
                max_tokens=64,
            )
        ):
            chunks.append(chunk)

        assert [chunk.text for chunk in chunks if chunk.text] == ["Hello ", "world"]
        assert chunks[-1].done is True
        assert chunks[-1].usage is not None
        assert chunks[-1].usage.total_tokens == 12

    asyncio.run(scenario())
