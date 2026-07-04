from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import AgentConfig, ChatMessage, ChatSession, Document, User
from app.infrastructure.db.models import AgentConfigModel, ChatMessageModel, ChatSessionModel, DocumentModel, UserModel


class SqlAlchemyUserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create(self, user: User) -> User:
        model = UserModel(
            id=str(user.id),
            email=user.email,
            password_hash=user.password_hash,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
        )
        self.session.add(model)
        self.session.commit()
        return user

    def get_by_email(self, email: str) -> User | None:
        model = self.session.scalar(select(UserModel).where(UserModel.email == email))
        return self._to_domain(model) if model else None

    def get_by_id(self, user_id: UUID) -> User | None:
        model = self.session.get(UserModel, str(user_id))
        return self._to_domain(model) if model else None

    def list(self) -> list[User]:
        return [self._to_domain(model) for model in self.session.scalars(select(UserModel)).all()]

    def _to_domain(self, model: UserModel) -> User:
        return User(
            id=UUID(model.id),
            email=model.email,
            password_hash=model.password_hash,
            full_name=model.full_name,
            role=model.role,
            is_active=model.is_active,
        )


class SqlAlchemyDocumentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create(self, document: Document) -> Document:
        model = DocumentModel(
            id=str(document.id),
            user_id=str(document.user_id),
            filename=document.filename,
            mime_type=document.mime_type,
            status=document.status,
        )
        self.session.add(model)
        self.session.commit()
        return document

    def get(self, document_id: UUID) -> Document | None:
        model = self.session.get(DocumentModel, str(document_id))
        return self._to_domain(model) if model else None

    def delete(self, document_id: UUID) -> None:
        model = self.session.get(DocumentModel, str(document_id))
        if model is not None:
            self.session.delete(model)
            self.session.commit()

    def list(self, user_id: UUID | None = None) -> list[Document]:
        query = select(DocumentModel)
        if user_id is not None:
            query = query.where(DocumentModel.user_id == str(user_id))
        return [self._to_domain(model) for model in self.session.scalars(query).all()]

    def _to_domain(self, model: DocumentModel) -> Document:
        return Document(id=UUID(model.id), user_id=UUID(model.user_id), filename=model.filename, mime_type=model.mime_type, status=model.status)


class SqlAlchemyChatRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_session(self, session_entity: ChatSession) -> ChatSession:
        model = ChatSessionModel(
            id=str(session_entity.id),
            user_id=str(session_entity.user_id),
            title=session_entity.title,
            provider=session_entity.provider,
            model=session_entity.model,
        )
        self.session.add(model)
        self.session.commit()
        return session_entity

    def get_session(self, session_id: UUID) -> ChatSession | None:
        model = self.session.get(ChatSessionModel, str(session_id))
        if model is None:
            return None
        return ChatSession(
            id=UUID(model.id),
            user_id=UUID(model.user_id),
            title=model.title,
            provider=model.provider,
            model=model.model,
        )

    def list_sessions(self, user_id: UUID) -> list[ChatSession]:
        query = select(ChatSessionModel).where(ChatSessionModel.user_id == str(user_id))
        return [
            ChatSession(id=UUID(model.id), user_id=UUID(model.user_id), title=model.title, provider=model.provider, model=model.model)
            for model in self.session.scalars(query).all()
        ]

    def delete_session(self, session_id: UUID) -> None:
        from sqlalchemy import delete
        self.session.execute(delete(ChatMessageModel).where(ChatMessageModel.session_id == str(session_id)))
        model = self.session.get(ChatSessionModel, str(session_id))
        if model:
            self.session.delete(model)
            self.session.commit()

    def add_message(self, message: ChatMessage) -> ChatMessage:
        model = ChatMessageModel(
            id=str(message.id),
            session_id=str(message.session_id),
            role=message.role,
            content=message.content,
        )
        self.session.add(model)
        self.session.commit()
        return message

    def list_messages(self, session_id: UUID) -> list[ChatMessage]:
        query = select(ChatMessageModel).where(ChatMessageModel.session_id == str(session_id))
        return [
            ChatMessage(
                id=UUID(model.id),
                session_id=UUID(model.session_id),
                role=model.role,
                content=model.content,
            )
            for model in self.session.scalars(query).all()
        ]


class SqlAlchemyAgentConfigRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, user_id: UUID) -> AgentConfig | None:
        model = self.session.scalar(select(AgentConfigModel).where(AgentConfigModel.user_id == str(user_id)))
        return self._to_domain(model) if model else None

    def upsert(self, config: AgentConfig) -> AgentConfig:
        model = self.session.scalar(select(AgentConfigModel).where(AgentConfigModel.user_id == str(config.user_id)))
        if model is None:
            model = AgentConfigModel(user_id=str(config.user_id))
            self.session.add(model)
        model.provider = config.provider
        model.model = config.model
        model.temperature = config.temperature
        model.max_tokens = config.max_tokens
        model.tools_enabled = config.tools_enabled
        model.memory_settings = config.memory_settings
        self.session.commit()
        return config

    def _to_domain(self, model: AgentConfigModel) -> AgentConfig:
        return AgentConfig(
            user_id=UUID(model.user_id),
            provider=model.provider,
            model=model.model,
            temperature=model.temperature,
            max_tokens=model.max_tokens,
            tools_enabled=model.tools_enabled or {},
            memory_settings=model.memory_settings or {},
        )
