"""Router node helpers."""

from __future__ import annotations

from app.agents.state import AgentState, ExecutionPlan, GraphNode


def build_execution_path(plan: ExecutionPlan) -> list[GraphNode]:
    path: list[GraphNode] = []
    if plan.needs_memory:
        path.append("memory")
    if plan.needs_rag:
        path.append("rag")
    if plan.tool_names:
        path.append("tools")
    path.append("response")
    # Skip reflection to avoid an extra LLM call; the RAG → response
    # pipeline is sufficient for a document Q&A platform.
    return path


def route_next(state: AgentState) -> GraphNode:
    pending = state.get("pending_nodes", [])
    if not pending:
        return "end"
    return pending[0]

