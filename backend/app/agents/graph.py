"""LangGraph workflow assembly."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, AsyncIterator

from langgraph.graph import END, START, StateGraph

from app.agents.nodes import AgentNodes
from app.agents.router import route_next
from app.agents.state import AgentState


logger = logging.getLogger(__name__)


@dataclass(slots=True)
class AgentDependencies:
    llm_factory: Any
    rag_service: Any
    memory_service: Any
    tool_executor: Any
    monitoring_service: Any


class LangGraphAgent:
    """Compiled LangGraph agent with modular nodes."""

    def __init__(self, dependencies: AgentDependencies) -> None:
        self.dependencies = dependencies
        self.nodes = AgentNodes(dependencies)
        self.graph = self._build_graph().compile()

    def _build_graph(self) -> StateGraph[AgentState]:
        graph = StateGraph(AgentState)
        graph.add_node("planner", self.nodes.planner_node)
        graph.add_node("router", self.nodes.router_node)
        graph.add_node("memory", self.nodes.memory_node)
        graph.add_node("rag", self.nodes.rag_node)
        graph.add_node("tools", self.nodes.tools_node)
        graph.add_node("response", self.nodes.response_node)
        graph.add_node("reflection", self.nodes.reflection_node)

        graph.add_edge(START, "planner")
        graph.add_edge("planner", "router")
        graph.add_conditional_edges("router", route_next, {"memory": "memory", "rag": "rag", "tools": "tools", "response": "response", "end": END})
        graph.add_conditional_edges("memory", route_next, {"rag": "rag", "tools": "tools", "response": "response", "end": END})
        graph.add_conditional_edges("rag", route_next, {"tools": "tools", "response": "response", "end": END})
        graph.add_conditional_edges("tools", route_next, {"response": "response", "end": END})
        graph.add_edge("response", END)
        return graph

    async def run(self, state: AgentState) -> AgentState:
        logger.info("agent.run session=%s", state.get("session_id"))
        result = await self.graph.ainvoke(state)
        return result

    async def stream(self, state: AgentState) -> AsyncIterator[AgentState]:
        async for chunk in self.graph.astream(state):
            yield chunk

