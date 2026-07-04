from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AI Agent Platform"
    app_env: str = "development"
    app_debug: bool = True
    secret_key: str = Field(default="change-me")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/aiplatform"
    vector_store_path: str = "./data/chroma"
    allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com"
    openai_default_model: str = "gpt-4o-mini"
    openai_timeout_seconds: float = 60.0
    openai_max_retries: int = 3
    openai_temperature: float = 0.2
    openai_top_p: float = 1.0
    openai_max_tokens: int = 1024
    openai_prompt_cost_per_1k_tokens: float = 0.0
    openai_completion_cost_per_1k_tokens: float = 0.0

    gemini_api_key: str | None = None
    gemini_base_url: str = "https://generativelanguage.googleapis.com"
    gemini_default_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: float = 60.0
    gemini_max_retries: int = 3
    gemini_temperature: float = 0.2
    gemini_top_p: float = 1.0
    gemini_max_tokens: int = 1024
    gemini_prompt_cost_per_1k_tokens: float = 0.0
    gemini_completion_cost_per_1k_tokens: float = 0.0

    claude_api_key: str | None = None
    claude_base_url: str = "https://api.anthropic.com"
    claude_default_model: str = "claude-3-5-sonnet-latest"
    claude_timeout_seconds: float = 60.0
    claude_max_retries: int = 3
    claude_temperature: float = 0.2
    claude_top_p: float = 1.0
    claude_max_tokens: int = 1024
    claude_prompt_cost_per_1k_tokens: float = 0.0
    claude_completion_cost_per_1k_tokens: float = 0.0

    groq_api_key: str | None = None
    groq_base_url: str = "https://api.groq.com"
    groq_default_model: str = "llama-3.1-8b-instant"
    groq_timeout_seconds: float = 60.0
    groq_max_retries: int = 3
    groq_temperature: float = 0.2
    groq_top_p: float = 1.0
    groq_max_tokens: int = 1024
    groq_prompt_cost_per_1k_tokens: float = 0.0
    groq_completion_cost_per_1k_tokens: float = 0.0

    ollama_base_url: str = "http://localhost:11434"
    ollama_default_model: str = "llama3.1"
    ollama_timeout_seconds: float = 60.0
    ollama_max_retries: int = 3
    ollama_temperature: float = 0.2
    ollama_top_p: float = 1.0
    ollama_max_tokens: int = 1024
    ollama_prompt_cost_per_1k_tokens: float = 0.0
    ollama_completion_cost_per_1k_tokens: float = 0.0
    default_llm_provider: str = "openai"
    agent_reflection_max_retries: int = 2
    rag_top_k: int = 4
    weather_api_base_url: str = "https://api.open-meteo.com"
    weather_api_timeout_seconds: float = 15.0
    tool_timeout_seconds: float = 30.0


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
