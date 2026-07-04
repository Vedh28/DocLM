"""Planner node logic."""

from __future__ import annotations

import json
import re
from typing import Any

from app.agents.prompts import PLANNER_PROMPT
from app.agents.state import ExecutionPlan
from app.services.llm.base_provider import LLMMessage, LLMRequest
from app.services.llm.provider_factory import ProviderFactory


def heuristic_plan(question: str) -> ExecutionPlan:
    lowered = question.lower()
    tool_names: list[str] = []
    tool_arguments: dict[str, dict[str, Any]] = {}
    # Always enable RAG - this is a document-centric corporate platform.
    # Every question should be checked against uploaded documents.
    needs_rag = True
    if any(keyword in lowered for keyword in ["weather", "forecast", "temperature", "rain"]):
        tool_names.append("weather")
        tool_arguments["weather"] = {"location": _guess_location(question)}
    if any(keyword in lowered for keyword in ["calculate", "compute", "sum", "multiply", "divide", "math"]):
        tool_names.append("calculator")
        tool_arguments["calculator"] = {"expression": _guess_expression(question)}
    if any(keyword in lowered for keyword in ["http://", "https://", "api", "rest"]):
        tool_names.append("http")
        tool_arguments["http"] = {"url": _guess_url(question), "method": "GET"}
    if any(keyword in lowered for keyword in ["sql", "postgres", "database", "table", "query"]):
        tool_names.append("postgres")
        tool_arguments["postgres"] = {"sql": _guess_sql(question)}
    if any(keyword in lowered for keyword in ["read file", "open file", "file reader"]):
        tool_names.append("file_reader")
        tool_arguments["file_reader"] = {"path": _guess_path(question)}

    if needs_rag and tool_names:
        route: str = "multiple_tools"
    elif needs_rag:
        route = "rag"
    elif tool_names:
        route = "tools" if len(tool_names) == 1 else "multiple_tools"
    else:
        route = "llm_only"

    return ExecutionPlan(
        route=route,  # type: ignore[arg-type]
        needs_memory=True,
        needs_rag=needs_rag,
        tool_names=tool_names,
        tool_arguments=tool_arguments,
        explanation="Heuristic fallback planner",
        confidence=0.4,
    )


class Planner:
    """Planner that prefers structured LLM output and falls back to heuristics."""

    def __init__(self, provider_factory: ProviderFactory) -> None:
        self.provider_factory = provider_factory

    async def plan(self, question: str) -> ExecutionPlan:
        # Try using a fast cloud provider for planning classification.
        # The planner only needs to produce a small JSON; Groq is ideal for speed.
        for provider_name in ("groq", None):
            try:
                provider = (
                    self.provider_factory.get(provider_name)
                    if provider_name
                    else self.provider_factory.default()
                )
                request = LLMRequest(
                    model=provider.config.default_model,
                    messages=[LLMMessage(role="user", content=question)],
                    system_prompt=PLANNER_PROMPT,
                    max_tokens=256,
                    temperature=0.0,
                    top_p=1.0,
                )
                response = await provider.generate(request)
                plan = self._parse_plan(response.text)
                if plan is not None:
                    return plan
            except Exception:
                continue
        return heuristic_plan(question)

    def _parse_plan(self, raw_text: str) -> ExecutionPlan | None:
        cleaned = raw_text.strip()
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            payload = json.loads(cleaned)
        except json.JSONDecodeError:
            return None
        try:
            return ExecutionPlan.model_validate(payload)
        except Exception:
            return None


def _guess_location(question: str) -> str:
    match = re.search(r"in ([A-Za-z0-9 ,.-]+)", question, re.IGNORECASE)
    if match:
        return match.group(1).strip().rstrip("?.")
    return question.split()[-1].rstrip("?.") if question.split() else "current location"


def _guess_expression(question: str) -> str:
    candidates = re.findall(r"[\d\.\+\-\*\/\(\)\s]+", question)
    expression = "".join(candidates).strip()
    return expression or "0"


def _guess_sql(question: str) -> str:
    if "orders" in question.lower():
        return "SELECT * FROM orders LIMIT 10"
    return "SELECT 1"


def _guess_url(question: str) -> str:
    match = re.search(r"https?://\S+", question)
    return match.group(0) if match else "https://example.com"


def _guess_path(question: str) -> str:
    match = re.search(r"([A-Za-z]:\\\\[^\s]+|/[\w./-]+)", question)
    return match.group(0) if match else "./README.md"

