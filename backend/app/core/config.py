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
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
