from __future__ import annotations

from uuid import UUID

from app.domain.models import ChatMessage, ChatSession
from app.domain.repositories import ChatRepository
from app.services.memory_service import MemoryService


class ChatService:
    def __init__(self, chats: ChatRepository, memory: MemoryService) -> None:
        self.chats = chats
        self.memory = memory

    def create_session(self, user_id: UUID, title: str, provider: str, model: str) -> ChatSession:
        session = ChatSession(user_id=user_id, title=title, provider=provider, model=model)
        return self.chats.create_session(session)

    def get_session(self, session_id: UUID) -> ChatSession | None:
        return self.chats.get_session(session_id)

    def list_sessions(self, user_id: UUID) -> list[ChatSession]:
        return self.chats.list_sessions(user_id)

    def add_user_message(self, session_id: UUID, content: str) -> ChatMessage:
        self.memory.append(session_id, content)
        return self.chats.add_message(ChatMessage(session_id=session_id, role="user", content=content))

    def add_assistant_message(self, session_id: UUID, content: str) -> ChatMessage:
        return self.chats.add_message(ChatMessage(session_id=session_id, role="assistant", content=content))

    def summarize_session(self, session_id: UUID) -> str:
        return self.memory.summarize(session_id)

    def delete_session(self, session_id: UUID) -> None:
        self.chats.delete_session(session_id)
