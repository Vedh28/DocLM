from __future__ import annotations

from uuid import UUID

from collections.abc import Generator

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.application.container import container
from app.infrastructure.db.session import SessionLocal
from app.infrastructure.repositories.sqlalchemy import (
    SqlAlchemyAgentConfigRepository,
    SqlAlchemyChatRepository,
    SqlAlchemyDocumentRepository,
    SqlAlchemyUserRepository,
)
from app.services.agent_service import AgentService
from app.services.auth_service import AuthService
from app.services.chat_service import ChatService
from app.services.document_service import DocumentService
from app.core.security import decode_access_token
from app.domain.models import User


def get_db_session() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def get_user_repository(db: Session = Depends(get_db_session)) -> SqlAlchemyUserRepository:
    return SqlAlchemyUserRepository(db)


def get_chat_repository(db: Session = Depends(get_db_session)) -> SqlAlchemyChatRepository:
    return SqlAlchemyChatRepository(db)


def get_document_repository(db: Session = Depends(get_db_session)) -> SqlAlchemyDocumentRepository:
    return SqlAlchemyDocumentRepository(db)


def get_agent_config_repository(db: Session = Depends(get_db_session)) -> SqlAlchemyAgentConfigRepository:
    return SqlAlchemyAgentConfigRepository(db)


def get_auth_service(users: SqlAlchemyUserRepository = Depends(get_user_repository)) -> AuthService:
    return AuthService(users)


def get_chat_service(
    chats: SqlAlchemyChatRepository = Depends(get_chat_repository),
) -> ChatService:
    return ChatService(chats, container.memory)


def get_document_service(
    documents: SqlAlchemyDocumentRepository = Depends(get_document_repository),
) -> DocumentService:
    return DocumentService(documents)


def get_agent_service(
    configs: SqlAlchemyAgentConfigRepository = Depends(get_agent_config_repository),
) -> AgentService:
    return AgentService(configs)


def get_current_user(
    authorization: str | None = Header(default=None),
    users: SqlAlchemyUserRepository = Depends(get_user_repository),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    token = authorization.split(" ", 1)[1]
    try:
        subject = decode_access_token(token)
        user_id = UUID(subject)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc
    user = users.get_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


def require_admin(current_user: User) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return current_user
