from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from types import SimpleNamespace
from uuid import uuid4

from app.agents.graph import AgentDependencies, LangGraphAgent
from app.agents.nodes import AgentNodes
from app.agents.prompts import PLANNER_PROMPT, REFLECTION_PROMPT, RESPONSE_PROMPT
from app.agents.state import ExecutionPlan, RetrievedDocument, ToolResult
from app.core.config import Settings
from app.services.llm.base_provider import LLMResponse, LLMUsage
from app.services.llm.provider_factory import ProviderFactory
from app.services.memory_service import MemoryService


@dataclass(slots=True)
class FakeProviderConfig:
    default_model: str = "fake-model"


class FakeProvider:
    def __init__(self, name: str, planner_payload=None, response_text="Final answer", reflection_payload=None) -> None:
        self.provider_name = name
        self.config = FakeProviderConfig()
        self.planner_payload = planner_payload
        self.response_text = response_text
        self.reflection_payload = reflection_payload or {
            "complete": True,
            "missing_items": [],
            "next_action": "response",
            "reason": "ok",
        }

    async def generate(self, request):
        if request.system_prompt == PLANNER_PROMPT:
            payload = self.planner_payload or {
                "route": "llm_only",
                "needs_memory": True,
                "needs_rag": False,
                "tool_names": [],
                "tool_arguments": {},
                "explanation": "fake planner",
                "confidence": 0.9,
                "top_k": 4,
                "max_retries": 2,
            }
            return LLMResponse(provider=self.provider_name, model=request.model, text=json.dumps(payload), usage=LLMUsage(3, 2, 5, 0.0))
        if request.system_prompt == RESPONSE_PROMPT:
            return LLMResponse(provider=self.provider_name, model=request.model, text=self.response_text, usage=LLMUsage(4, 6, 10, 0.0))
        if request.system_prompt == REFLECTION_PROMPT:
            return LLMResponse(provider=self.provider_name, model=request.model, text=json.dumps(self.reflection_payload), usage=LLMUsage(2, 2, 4, 0.0))
        return LLMResponse(provider=self.provider_name, model=request.model, text=self.response_text)

    async def stream(self, request):
        if False:
            yield None


class FakeProviderFactory:
    def __init__(self, provider: FakeProvider) -> None:
        self.provider = provider

    def default(self):
        return self.provider

    def get(self, provider_name: str):
        return self.provider


class FakeRagService:
    def search(self, query: str, top_k: int = 4):
        return [
            {
                "chunk_id": "chunk-1",
                "text": "The policy says the answer is 5.",
                "metadata": {"document_id": "doc-1", "filename": "policy.txt", "chunk_index": 0},
                "distance": 0.1,
            }
        ][:top_k]


class FakeToolExecutor:
    async def execute(self, tool_name: str, arguments: dict[str, object]):
        if tool_name == "calculator":
            return {"expression": arguments["expression"], "result": 5}
        return {"tool": tool_name, "arguments": arguments}


def build_nodes(provider: FakeProvider | None = None, planner_payload=None, reflection_payload=None):
    provider = provider or FakeProvider("openai", planner_payload=planner_payload, reflection_payload=reflection_payload)
    dependencies = AgentDependencies(
        llm_factory=FakeProviderFactory(provider),
        rag_service=FakeRagService(),
        memory_service=MemoryService(),
        tool_executor=FakeToolExecutor(),
        monitoring_service=SimpleNamespace(),
    )
    return AgentNodes(dependencies), dependencies


def test_planner_node_builds_execution_plan() -> None:
    dependencies = AgentDependencies(
        llm_factory=ProviderFactory(Settings()),
        rag_service=FakeRagService(),
        memory_service=MemoryService(),
        tool_executor=FakeToolExecutor(),
        monitoring_service=SimpleNamespace(),
    )
    nodes = AgentNodes(dependencies)

    async def scenario() -> None:
        state = await nodes.planner_node({"question": "Calculate 2 + 3 and read the document", "logs": []})
        plan = state["execution_plan"]
        assert plan.route == "multiple_tools"
        assert "calculator" in plan.tool_names
        assert plan.needs_rag is True

    asyncio.run(scenario())


def test_memory_node_injects_summary_and_preferences() -> None:
    nodes, dependencies = build_nodes()
    session_id = uuid4()
    user_id = uuid4()
    dependencies.memory_service.append(session_id, "Hello")
    dependencies.memory_service.append(session_id, "Remember my preference")
    dependencies.memory_service.add_preference(user_id, "Prefer concise answers")

    async def scenario() -> None:
        state = await nodes.memory_node({"session_id": str(session_id), "user_id": str(user_id), "pending_nodes": ["response"]})
        assert state["memory_summary"] != "No conversation history."
        assert state["long_term_preferences"] == ["Prefer concise answers"]
        assert state["pending_nodes"] == []

    asyncio.run(scenario())


def test_rag_node_returns_citations() -> None:
    nodes, _ = build_nodes()

    async def scenario() -> None:
        state = await nodes.rag_node(
            {
                "question": "What does the policy say?",
                "execution_plan": ExecutionPlan(route="rag", needs_memory=True, needs_rag=True, tool_names=[], tool_arguments={}, top_k=4),
                "pending_nodes": ["rag", "response"],
            }
        )
        assert len(state["retrieved_documents"]) == 1
        assert state["citations"][0]["filename"] == "policy.txt"
        assert state["pending_nodes"] == ["response"]

    asyncio.run(scenario())


def test_tools_node_executes_requested_tools() -> None:
    nodes, _ = build_nodes()

    async def scenario() -> None:
        state = await nodes.tools_node(
            {
                "execution_plan": ExecutionPlan(
                    route="tools",
                    needs_memory=True,
                    needs_rag=False,
                    tool_names=["calculator"],
                    tool_arguments={"calculator": {"expression": "2 + 3"}},
                ),
                "pending_nodes": ["tools", "response"],
            }
        )
        assert state["tool_results"]["calculator"].output["result"] == 5
        assert state["pending_nodes"] == ["response"]

    asyncio.run(scenario())


def test_response_node_combines_context() -> None:
    provider = FakeProvider("openai", response_text="Here is the answer")
    nodes, _ = build_nodes(provider=provider)

    async def scenario() -> None:
        state = await nodes.response_node(
            {
                "question": "What is the answer?",
                "provider_name": "openai",
                "model_name": "fake-model",
                "memory_summary": "Short summary",
                "long_term_preferences": ["concise"],
                "retrieved_documents": [
                    RetrievedDocument(
                        document_id="doc-1",
                        chunk_id="chunk-1",
                        content="Evidence",
                        score=0.9,
                        citation={"filename": "policy.txt"},
                    )
                ],
                "tool_results": {"calculator": ToolResult(name="calculator", output={"result": 5})},
                "pending_nodes": ["response", "reflection"],
            }
        )
        assert state["final_answer"] == "Here is the answer"
        assert state["pending_nodes"] == ["reflection"]

    asyncio.run(scenario())


def test_reflection_node_requeues_missing_work() -> None:
    provider = FakeProvider(
        "openai",
        reflection_payload={
            "complete": False,
            "missing_items": ["Need more evidence"],
            "next_action": "rag",
            "reason": "missing evidence",
        },
    )
    nodes, _ = build_nodes(provider=provider)

    async def scenario() -> None:
        state = await nodes.reflection_node(
            {
                "question": "Need more info",
                "provider_name": "openai",
                "model_name": "fake-model",
                "final_answer": "Incomplete answer",
                "pending_nodes": ["reflection"],
                "retry_count": 0,
                "max_retries": 2,
            }
        )
        assert state["retry_count"] == 1
        assert state["pending_nodes"] == ["rag"]
        assert state["reflection"].complete is False

    asyncio.run(scenario())


def test_langgraph_agent_complete_flow() -> None:
    provider = FakeProvider(
        "openai",
        planner_payload={
            "route": "multiple_tools",
            "needs_memory": True,
            "needs_rag": True,
            "tool_names": ["calculator"],
            "tool_arguments": {"calculator": {"expression": "2 + 3"}},
            "explanation": "use rag and calculator",
            "confidence": 0.95,
            "top_k": 4,
            "max_retries": 2,
        },
        response_text="The document and the calculator both say the answer is 5.",
        reflection_payload={
            "complete": True,
            "missing_items": [],
            "next_action": "response",
            "reason": "complete",
        },
    )
    dependencies = AgentDependencies(
        llm_factory=FakeProviderFactory(provider),
        rag_service=FakeRagService(),
        memory_service=MemoryService(),
        tool_executor=FakeToolExecutor(),
        monitoring_service=SimpleNamespace(),
    )
    agent = LangGraphAgent(dependencies)

    async def scenario() -> None:
        result = await agent.run(
            {
                "user_id": str(uuid4()),
                "session_id": str(uuid4()),
                "question": "According to the document, what is 2 + 3?",
                "provider_name": "openai",
                "model_name": "fake-model",
                "messages": [],
                "retry_count": 0,
                "max_retries": 2,
                "logs": [],
            }
        )
        assert result["final_answer"] == "The document and the calculator both say the answer is 5."
        assert result["citations"][0]["filename"] == "policy.txt"
        assert result["tool_results"]["calculator"].output["result"] == 5

    asyncio.run(scenario())
