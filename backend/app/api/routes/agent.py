from fastapi import APIRouter, Depends

from app.api.deps import get_agent_service, get_current_user
from app.application.container import container

from app.schemas.agent import AgentConfigResponse, AgentConfigUpdate

router = APIRouter()


@router.get("/config", response_model=AgentConfigResponse)
def get_config(current_user=Depends(get_current_user), agent_service=Depends(get_agent_service)) -> AgentConfigResponse:
    config = agent_service.get_config(current_user.id)
    return AgentConfigResponse(
        provider=config.provider,
        model=config.model,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
        tools_enabled=config.tools_enabled,
        memory_settings=config.memory_settings,
    )


@router.put("/config", response_model=AgentConfigResponse)
def update_config(
    payload: AgentConfigUpdate,
    current_user=Depends(get_current_user),
    agent_service=Depends(get_agent_service),
) -> AgentConfigResponse:
    current = agent_service.get_config(current_user.id)
    updated = current.__class__(
        user_id=current.user_id,
        provider=payload.provider or current.provider,
        model=payload.model or current.model,
        temperature=payload.temperature if payload.temperature is not None else current.temperature,
        max_tokens=payload.max_tokens if payload.max_tokens is not None else current.max_tokens,
        tools_enabled=current.tools_enabled,
        memory_settings=current.memory_settings,
    )
    saved = agent_service.update_config(updated)
    return AgentConfigResponse(
        provider=saved.provider,
        model=saved.model,
        temperature=saved.temperature,
        max_tokens=saved.max_tokens,
        tools_enabled=saved.tools_enabled,
        memory_settings=saved.memory_settings,
    )


@router.get("/providers")
def list_providers() -> dict[str, object]:
    return {
        "providers": container.llm_factory.list_providers(),
        "default_provider": container.llm_factory.default().provider_name,
        "summaries": [
            {
                "name": item.name,
                "model": item.model,
                "base_url": item.base_url,
                "enabled": item.enabled,
            }
            for item in container.llm_factory.summary()
        ],
    }
