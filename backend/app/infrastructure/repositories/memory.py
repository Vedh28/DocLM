from __future__ import annotations

from collections import defaultdict
from uuid import UUID

from app.domain.models import AgentConfig, ChatMessage, ChatSession, Document, User


class InMemoryUserRepository:
    def __init__(self) -> None:
        self._users: dict[UUID, User] = {}

    def create(self, user: User) -> User:
        self._users[user.id] = user
        return user

    def get_by_email(self, email: str) -> User | None:
        return next((user for user in self._users.values() if user.email == email), None)

    def get_by_id(self, user_id: UUID) -> User | None:
        return self._users.get(user_id)

    def list(self) -> list[User]:
        return list(self._users.values())


class InMemoryChatRepository:
    def __init__(self) -> None:
        self._sessions: dict[UUID, ChatSession] = {}
        self._messages: dict[UUID, list[ChatMessage]] = defaultdict(list)

    def create_session(self, session: ChatSession) -> ChatSession:
        self._sessions[session.id] = session
        return session

    def get_session(self, session_id: UUID) -> ChatSession | None:
        return self._sessions.get(session_id)

    def list_sessions(self, user_id: UUID) -> list[ChatSession]:
        return [session for session in self._sessions.values() if session.user_id == user_id]

    def add_message(self, message: ChatMessage) -> ChatMessage:
        self._messages[message.session_id].append(message)
        return message

    def list_messages(self, session_id: UUID) -> list[ChatMessage]:
        return list(self._messages[session_id])


class InMemoryDocumentRepository:
    def __init__(self) -> None:
        self._documents: dict[UUID, Document] = {}

    def create(self, document: Document) -> Document:
        self._documents[document.id] = document
        return document

    def get(self, document_id: UUID) -> Document | None:
        return self._documents.get(document_id)

    def delete(self, document_id: UUID) -> None:
        self._documents.pop(document_id, None)

    def list(self, user_id: UUID | None = None) -> list[Document]:
        if user_id is None:
            return list(self._documents.values())
        return [document for document in self._documents.values() if document.user_id == user_id]


class InMemoryAgentConfigRepository:
    def __init__(self) -> None:
        self._configs: dict[UUID, AgentConfig] = {}

    def get(self, user_id: UUID) -> AgentConfig | None:
        return self._configs.get(user_id)

    def upsert(self, config: AgentConfig) -> AgentConfig:
        self._configs[config.user_id] = config
        return config
