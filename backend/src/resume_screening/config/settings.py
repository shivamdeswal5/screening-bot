"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for API and worker processes."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Resume Screening Bot"
    app_env: str = "development"
    log_level: str = "INFO"

    database_url: str = Field(min_length=1)
    redis_url: str = Field(min_length=1)

    default_tenant_id: str = "zemonk"
    default_user_id: str = "hr-default"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings loaded from environment."""
    return Settings()
