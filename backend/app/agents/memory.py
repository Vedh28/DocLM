"""Memory helpers for LangGraph nodes."""

from __future__ import annotations

from uuid import UUID

from app.services.memory_service import MemoryService


def load_conversation_memory(memory_service: MemoryService, session_id: str, user_id: str) -> tuple[str, list[str]]:
    """Load short-term summary and long-term preferences."""

    session_uuid = UUID(session_id)
    user_uuid = UUID(user_id)
    summary = memory_service.summarize(session_uuid)
    preferences = memory_service.get_preferences(user_uuid)
    return summary, preferences

