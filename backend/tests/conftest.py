"""Pytest configuration and shared test helpers."""

from collections.abc import Iterator

import pytest

from resume_screening.config.settings import Settings, get_settings


@pytest.fixture(autouse=True)
def clear_settings_cache() -> Iterator[None]:
    """Ensure cached settings do not leak across test cases."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def unit_settings() -> Settings:
    """Return explicit in-memory settings for unit tests."""
    return Settings(
        _env_file=None,
        database_url="postgresql+psycopg://user:pass@localhost:5432/test_db",
        redis_url="redis://localhost:6379/0",
    )
