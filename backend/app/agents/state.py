"""Strongly typed graph state and execution models."""

from __future__ import annotations

from typing import Any, Literal, NotRequired, TypedDict

from pydantic import BaseModel, Field

from app.services.llm.base_provider import LLMMessage


AgentRoute = Literal["llm_only", "rag", "tools", "multiple_tools"]
GraphNode = Literal["memory", "rag", "tools", "response", "reflection", "end"]


class ExecutionPlan(BaseModel):
    route: AgentRoute = "llm_only"
    needs_memory: bool = True
    needs_rag: bool = False
    tool_names: list[str] = Field(default_factory=list)
    tool_arguments: dict[str, dict[str, Any]] = Field(default_factory=dict)
    explanation: str = ""
    confidence: float = 0.5
    top_k: int = 4
    max_retries: int = 2


class RetrievedDocument(BaseModel):
    document_id: str
    chunk_id: str
    content: str
    score: float
    citation: dict[str, Any] = Field(default_factory=dict)


class ToolCall(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolResult(BaseModel):
    name: str
    output: Any
    status: str = "ok"


class ReflectionResult(BaseModel):
    complete: bool = False
    missing_items: list[str] = Field(default_factory=list)
    next_action: str = "response"
    reason: str = ""


class AgentState(TypedDict, total=False):
    user_id: str
    session_id: str
    question: str
    provider_name: str
    model_name: str
    messages: list[LLMMessage]
    memory_summary: str
    long_term_preferences: list[str]
    execution_plan: ExecutionPlan
    pending_nodes: list[GraphNode]
    retrieved_documents: list[RetrievedDocument]
    citations: list[dict[str, Any]]
    tool_calls: list[ToolCall]
    tool_results: dict[str, ToolResult]
    draft_answer: str
    final_answer: str
    reflection: ReflectionResult
    retry_count: int
    max_retries: int
    logs: list[str]

