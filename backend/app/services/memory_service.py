from __future__ import annotations

from collections import defaultdict
from uuid import UUID


class MemoryService:
    def __init__(self) -> None:
        self.short_term: dict[UUID, list[str]] = defaultdict(list)
        self.long_term: dict[UUID, list[str]] = defaultdict(list)
        self.preferences: dict[UUID, list[str]] = defaultdict(list)

    def append(self, session_id: UUID, message: str) -> None:
        self.short_term[session_id].append(message)

    def summarize(self, session_id: UUID) -> str:
        messages = self.short_term.get(session_id, [])
        if not messages:
            return "No conversation history."
        summary = " | ".join(messages[-3:])
        self.long_term[session_id].append(summary)
        return summary

    def add_preference(self, user_id: UUID, preference: str) -> None:
        self.preferences[user_id].append(preference)

    def get_preferences(self, user_id: UUID) -> list[str]:
        return list(self.preferences.get(user_id, []))
