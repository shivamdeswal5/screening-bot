import pytest
from pydantic import ValidationError

from resume_screening.config.settings import Settings


def test_settings_loads_explicit_values() -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://postgres:postgres@db:5432/app",
        redis_url="redis://cache:6379/0",
    )

    assert settings.default_tenant_id == "zemonk"
    assert settings.default_user_id == "hr-default"
    assert settings.app_env == "development"


def test_settings_fails_when_required_urls_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
