import json
from collections.abc import AsyncGenerator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from app.api.deps import get_chat_service, get_current_user
from app.application.container import container
from app.core.config import settings
from app.services.llm.base_provider import LLMMessage
from app.schemas.chat import ChatMessageCreate, ChatMessageResponse, ChatSessionCreate, ChatSessionResponse

router = APIRouter()


@router.post("/sessions", response_model=ChatSessionResponse)
def create_session(
    payload: ChatSessionCreate,
    current_user=Depends(get_current_user),
    chat_service=Depends(get_chat_service),
) -> ChatSessionResponse:
    session = chat_service.create_session(
        current_user.id,
        payload.title or "New chat",
        payload.provider or "openai",
        payload.model or "gpt-4o-mini",
    )
    return ChatSessionResponse(
        id=str(session.id),
        title=session.title,
        provider=session.provider,
        model=session.model,
    )


@router.get("/sessions", response_model=list[ChatSessionResponse])
def list_sessions(current_user=Depends(get_current_user), chat_service=Depends(get_chat_service)) -> list[ChatSessionResponse]:
    sessions = chat_service.list_sessions(current_user.id)
    return [
        ChatSessionResponse(id=str(session.id), title=session.title, provider=session.provider, model=session.model)
        for session in sessions
    ]


@router.post("/sessions/{session_id}/messages", response_model=ChatMessageResponse)
def add_message(
    session_id: str,
    payload: ChatMessageCreate,
    current_user=Depends(get_current_user),
    chat_service=Depends(get_chat_service),
) -> ChatMessageResponse:
    session = chat_service.get_session(UUID(session_id))
    if session is None or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    message = chat_service.add_user_message(session.id, payload.content)
    return ChatMessageResponse(id=str(message.id), role=message.role, content=message.content)


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageResponse])
def list_messages(
    session_id: str,
    current_user=Depends(get_current_user),
    chat_service=Depends(get_chat_service),
) -> list[ChatMessageResponse]:
    session = chat_service.get_session(UUID(session_id))
    if session is None or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    messages = chat_service.chats.list_messages(session.id)
    return [
        ChatMessageResponse(id=str(message.id), role=message.role, content=message.content)
        for message in messages
    ]


@router.delete("/sessions/{session_id}")
def delete_session(
    session_id: str,
    current_user=Depends(get_current_user),
    chat_service=Depends(get_chat_service),
) -> dict[str, str]:
    session = chat_service.get_session(UUID(session_id))
    if session is None or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    chat_service.delete_session(session.id)
    return {"status": "deleted"}


@router.get("/sessions/{session_id}/stream")
def stream_chat(
    session_id: str,
    provider: str | None = None,
    model: str | None = None,
    current_user=Depends(get_current_user),
    chat_service=Depends(get_chat_service),
) -> StreamingResponse:
    session = chat_service.get_session(UUID(session_id))
    if session is None or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    messages = chat_service.chats.list_messages(session.id)
    latest_user_message = next((message for message in reversed(messages) if message.role == "user"), None)
    if latest_user_message is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No user message available")

    graph_state = {
        "user_id": str(current_user.id),
        "session_id": str(session.id),
        "question": latest_user_message.content,
        "provider_name": provider or session.provider,
        "model_name": model or session.model,
        "messages": [LLMMessage(role=message.role, content=message.content) for message in messages],
        "retry_count": 0,
        "max_retries": settings.agent_reflection_max_retries,
        "logs": [],
    }

    async def event_stream() -> AsyncGenerator[str, None]:
        result = await container.agent_graph.run(graph_state)
        answer = result.get("final_answer", "")
        chat_service.add_assistant_message(session.id, answer)
        for index in range(0, len(answer), 120):
            chunk = answer[index : index + 120]
            yield f"data: {json.dumps({'type': 'token', 'content': chunk})}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'content': ''})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/sessions/{session_id}/summary")
def summarize_chat(
    session_id: str,
    current_user=Depends(get_current_user),
    chat_service=Depends(get_chat_service),
) -> dict[str, str]:
    session = chat_service.get_session(UUID(session_id))
    if session is None or session.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    return {"summary": chat_service.summarize_session(session.id)}
