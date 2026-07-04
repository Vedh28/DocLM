from pydantic import BaseModel


class AgentConfigResponse(BaseModel):
    provider: str
    model: str
    temperature: float
    max_tokens: int
    tools_enabled: dict[str, bool]
    memory_settings: dict[str, str]


class AgentConfigUpdate(BaseModel):
    provider: str | None = None
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None

