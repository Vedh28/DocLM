from pydantic import BaseModel


class UsageMetricResponse(BaseModel):
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float

