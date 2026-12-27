from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./twiggy.db"
    dev_auth_enabled: bool = False
    token_signing_secret: str = ""
    token_ttl_seconds: int = 3600
    order_confirmation_ttl_seconds: int = 300
    cors_origins: str = ""
    travel_speed_kmh: float = 20.0
    travel_buffer_minutes: int = 5
    groq_api_key: str = ""
    groq_model: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    mcp_server_url: str = "http://127.0.0.1:8000/mcp/"
    genie_provider_timeout_seconds: float = 45.0
    genie_tool_timeout_seconds: float = 20.0
    genie_max_tool_rounds: int = 6
    genie_max_llm_calls_per_turn: int = 14
    genie_max_agent_iterations: int = 3
    groq_retry_max_attempts: int = 3
    groq_retry_max_wait_seconds: float = 30.0
    groq_retry_base_delay_seconds: float = 0.5
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
