"""LangGraph node implementations."""

from __future__ import annotations

import json
import logging
from typing import Any

from app.agents.memory import load_conversation_memory
from app.agents.planner import Planner
from app.agents.router import build_execution_path
from pydantic import BaseModel

from app.agents.state import AgentState, ReflectionResult, RetrievedDocument, ToolCall, ToolResult
from app.agents.prompts import REFLECTION_PROMPT, RESPONSE_PROMPT
from app.services.llm.base_provider import LLMMessage, LLMRequest


logger = logging.getLogger(__name__)


class AgentNodes:
    """Bundle of independently testable LangGraph nodes."""

    def __init__(self, dependencies) -> None:
        self.dependencies = dependencies
        self.planner = Planner(dependencies.llm_factory)
        self.tools = dependencies.tool_executor

    async def planner_node(self, state: AgentState) -> AgentState:
        question = state["question"]
        logger.info("planner_node question=%s", question)
        plan = await self.planner.plan(question)
        pending_nodes = build_execution_path(plan)
        return {
            **state,
            "execution_plan": plan,
            "pending_nodes": pending_nodes,
            "logs": state.get("logs", []) + [f"planner:{plan.route}"],
        }

    async def router_node(self, state: AgentState) -> AgentState:
        pending_nodes = state.get("pending_nodes", [])
        logger.info("router_node next=%s", pending_nodes[0] if pending_nodes else "end")
        return {**state, "pending_nodes": pending_nodes}

    async def memory_node(self, state: AgentState) -> AgentState:
        summary, preferences = load_conversation_memory(
            self.dependencies.memory_service,
            state["session_id"],
            state["user_id"],
        )
        logger.info("memory_node summary_len=%s preferences=%s", len(summary), len(preferences))
        return {
            **state,
            "memory_summary": summary,
            "long_term_preferences": preferences,
            "pending_nodes": state.get("pending_nodes", [])[1:],
        }

    async def rag_node(self, state: AgentState) -> AgentState:
        import uuid
        plan = state["execution_plan"]
        question = state["question"]
        user_id = uuid.UUID(state["user_id"])
        # Limit top_k to 3 to keep prompt size small and avoid Groq 429 rate limit errors
        limit_k = min(3, plan.top_k) if plan.top_k else 3
        raw_results = self.dependencies.rag_service.search(user_id, question, limit_k)
        reranked = self._rerank(question, raw_results)
        retrieved_documents = [
            RetrievedDocument(
                document_id=str(item["metadata"].get("document_id", "")),
                chunk_id=str(item["chunk_id"]),
                content=str(item["text"]),
                score=float(item["score"]),
                citation={
                    "filename": item["metadata"].get("filename"),
                    "chunk_index": item["metadata"].get("chunk_index"),
                    "distance": item["distance"],
                },
            )
            for item in reranked
        ]
        citations = [doc.citation | {"document_id": doc.document_id, "chunk_id": doc.chunk_id} for doc in retrieved_documents]
        return {
            **state,
            "retrieved_documents": retrieved_documents,
            "citations": citations,
            "pending_nodes": state.get("pending_nodes", [])[1:],
        }

    async def tools_node(self, state: AgentState) -> AgentState:
        plan = state["execution_plan"]
        tool_results: dict[str, ToolResult] = dict(state.get("tool_results", {}))
        tool_calls: list[ToolCall] = list(state.get("tool_calls", []))
        for tool_name in plan.tool_names:
            arguments = plan.tool_arguments.get(tool_name, {})
            logger.info("tools_node tool=%s", tool_name)
            output = await self.tools.execute(tool_name, arguments)
            tool_calls.append(ToolCall(name=tool_name, arguments=arguments))
            tool_results[tool_name] = ToolResult(name=tool_name, output=output)
        return {
            **state,
            "tool_calls": tool_calls,
            "tool_results": tool_results,
            "pending_nodes": state.get("pending_nodes", [])[1:],
        }

    async def response_node(self, state: AgentState) -> AgentState:
        provider = self.dependencies.llm_factory.get(state["provider_name"])
        prompt = self._build_response_prompt(state)
        request = LLMRequest(
            model=state["model_name"],
            messages=[LLMMessage(role="user", content=prompt)],
            system_prompt=RESPONSE_PROMPT,
            temperature=0.2,
            max_tokens=1024,
            top_p=0.9,
        )
        try:
            response = await provider.generate(request)
            final_answer = response.text
            token_count = response.usage.total_tokens if response.usage else 0
            cost = response.usage.estimated_cost_usd if response.usage else 0.0
        except Exception as exc:  # noqa: BLE001
            logger.warning("response_node fallback used: %s", exc)
            final_answer = self._fallback_answer(state)
            token_count = len(final_answer.split())
            cost = 0.0
        logger.info("response_node tokens=%s cost=%s", token_count, cost)
        return {
            **state,
            "draft_answer": final_answer,
            "final_answer": final_answer,
            "pending_nodes": state.get("pending_nodes", [])[1:],
        }

    async def reflection_node(self, state: AgentState) -> AgentState:
        if state.get("retry_count", 0) >= state.get("max_retries", 2):
            return {**state, "reflection": ReflectionResult(complete=True, reason="retry limit reached"), "pending_nodes": []}
        provider = self.dependencies.llm_factory.get(state["provider_name"])
        request = LLMRequest(
            model=state["model_name"],
            messages=[LLMMessage(role="user", content=self._build_reflection_prompt(state))],
            system_prompt=REFLECTION_PROMPT,
            temperature=0.0,
            max_tokens=128,
            top_p=1.0,
        )
        try:
            response = await provider.generate(request)
            reflection = self._parse_reflection(response.text)
        except Exception as exc:  # noqa: BLE001
            reflection = ReflectionResult(complete=True, reason=f"reflection fallback: {exc}")

        pending_nodes = state.get("pending_nodes", [])[1:]
        if not reflection.complete:
            retry_count = state.get("retry_count", 0) + 1
            next_action = reflection.next_action if reflection.next_action in {"rag", "tools", "response"} else "response"
            pending_nodes = [next_action] + pending_nodes
            return {
                **state,
                "retry_count": retry_count,
                "reflection": reflection,
                "pending_nodes": pending_nodes,
            }
        return {
            **state,
            "reflection": reflection,
            "pending_nodes": pending_nodes,
        }

    def _rerank(self, question: str, results: list[dict[str, Any]]) -> list[dict[str, Any]]:
        question_terms = set(question.lower().split())

        def score(item: dict[str, Any]) -> float:
            text = str(item.get("text", ""))
            overlap = len(question_terms.intersection(text.lower().split()))
            distance = float(item.get("distance") or 0.0)
            return overlap - distance

        ranked = []
        for item in results:
            ranked.append({**item, "score": score(item)})
        ranked.sort(key=lambda item: item["score"], reverse=True)
        return ranked

    def _build_response_prompt(self, state: AgentState) -> str:
        docs = state.get("retrieved_documents", [])
        memory_summary = state.get("memory_summary", "")
        history = state.get("messages", [])
        
        # Format documents cleanly for the LLM to read easily
        formatted_docs = []
        for i, doc in enumerate(docs, 1):
            filename = "Unknown"
            if hasattr(doc, "citation") and isinstance(doc.citation, dict):
                filename = doc.citation.get("filename", "Unknown")
            elif isinstance(doc, dict) and "citation" in doc and isinstance(doc["citation"], dict):
                filename = doc["citation"].get("filename", "Unknown")
            
            content = ""
            if hasattr(doc, "content"):
                content = doc.content
            elif isinstance(doc, dict):
                content = doc.get("content", "")
            else:
                content = str(doc)
            
            formatted_docs.append(f"--- START DOCUMENT {i} (File: {filename}) ---\n{content}\n--- END DOCUMENT {i} ---")
        
        docs_str = "\n\n".join(formatted_docs) if formatted_docs else "No documents found."

        # Format history cleanly
        formatted_history = []
        for msg in history:
            role = "User"
            content = ""
            if hasattr(msg, "role"):
                role = msg.role.capitalize()
                content = msg.content
            elif isinstance(msg, dict):
                role = str(msg.get("role", "User")).capitalize()
                content = msg.get("content", "")
            formatted_history.append(f"{role}: {content}")
        
        history_str = "\n".join(formatted_history)

        parts = [
            f"Conversation Summary:\n{memory_summary}" if memory_summary else "",
            f"Recent Chat History:\n{history_str}" if history_str else "",
            f"Retrieved documents:\n{docs_str}",
            f"Question: {state['question']}",
        ]
        return "\n\n".join(p for p in parts if p)

    def _build_reflection_prompt(self, state: AgentState) -> str:
        return json.dumps(
            {
                "question": state["question"],
                "answer": state.get("final_answer", ""),
                "citations": state.get("citations", []),
                "tool_results": list(state.get("tool_results", {}).keys()),
            }
        )

    def _parse_reflection(self, raw_text: str) -> ReflectionResult:
        cleaned = raw_text.strip().strip("`")
        try:
            payload = json.loads(cleaned)
        except json.JSONDecodeError:
            lower = raw_text.lower()
            if "incomplete" in lower or "missing" in lower:
                return ReflectionResult(complete=False, missing_items=["missing information"], next_action="response", reason=raw_text)
            return ReflectionResult(complete=True, reason=raw_text)
        return ReflectionResult.model_validate(payload)

    def _fallback_answer(self, state: AgentState) -> str:
        provider_name = state.get("provider_name", "ollama")
        citations = state.get("citations", [])
        
        message = (
            f"The local model ({provider_name}) is currently taking too long to respond or is offline. "
            "To get instant responses, please select a cloud-based provider like **Groq** or **Gemini** from the dropdown menu in the header.\n\n"
        )
        
        if citations:
            message += "**Search results found in documents:**\n"
            seen_files = set()
            for cit in citations:
                filename = cit.get("filename", "Unknown file")
                if filename not in seen_files:
                    message += f"- {filename}\n"
                    seen_files.add(filename)
        else:
            message += "No relevant information could be retrieved from your documents for this question."
            
        return message
