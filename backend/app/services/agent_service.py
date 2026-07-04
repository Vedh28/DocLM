from __future__ import annotations

from uuid import UUID

from app.domain.models import AgentConfig
from app.domain.repositories import AgentConfigRepository


class AgentService:
    def __init__(self, configs: AgentConfigRepository) -> None:
        self.configs = configs

    def get_config(self, user_id: UUID) -> AgentConfig:
        config = self.configs.get(user_id)
        if config is None:
            config = AgentConfig(
                user_id=user_id,
                tools_enabled={"documents": True, "database": True, "api": True, "workflows": True},
                memory_settings={"short_term": "session", "long_term": "summary"},
            )
            self.configs.upsert(config)
        return config

    def update_config(self, config: AgentConfig) -> AgentConfig:
        return self.configs.upsert(config)

