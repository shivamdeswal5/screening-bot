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

    google_drive_api_key: str | None = None
    resume_fetch_timeout_seconds: float = Field(default=15.0, gt=0)
    resume_max_bytes: int = Field(default=10 * 1024 * 1024, gt=0)

    github_token: str | None = None
    github_timeout_seconds: float = Field(default=10.0, gt=0)
    project_link_timeout_seconds: float = Field(default=20.0, gt=0)
    github_cache_ttl_seconds: int = Field(default=3600, gt=0)
    link_cache_ttl_seconds: int = Field(default=1800, gt=0)

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    llm_prompt_version: str = "v1"
    llm_timeout_seconds: float = Field(default=30.0, gt=0)
    llm_cache_ttl_seconds: int = Field(default=86400, gt=0)

    storage_dir: str = "/app/storage"
    retention_days: int = Field(default=90, gt=0)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings loaded from environment."""
    return Settings()
