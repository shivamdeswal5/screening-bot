import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from resume_screening.config.settings import Settings
from resume_screening.infrastructure.db.session import create_db_engine
from resume_screening.main import create_app

EXPECTED_TABLES = {
    "jobs",
    "candidates",
    "resume_extracts",
    "screening_results",
    "overrides",
}


def _live_settings() -> Settings:
    database_url = os.environ.get("DATABASE_URL")
    redis_url = os.environ.get("REDIS_URL")
    if not database_url or not redis_url:
        pytest.skip("DATABASE_URL and REDIS_URL required for integration tests")
    return Settings(
        _env_file=None,
        database_url=database_url,
        redis_url=redis_url,
    )


@pytest.mark.integration
def test_schema_has_expected_tables_and_tenant_columns() -> None:
    settings = _live_settings()
    engine = create_db_engine(settings.database_url)
    try:
        inspector = inspect(engine)
        table_names = set(inspector.get_table_names())
        assert EXPECTED_TABLES.issubset(table_names)

        for table in EXPECTED_TABLES:
            column_names = {col["name"] for col in inspector.get_columns(table)}
            assert {"tenant_id", "created_at", "updated_at"}.issubset(
                column_names
            ), f"Missing audit/tenant columns in {table}"
    finally:
        engine.dispose()


@pytest.mark.integration
def test_health_endpoint_with_live_services() -> None:
    settings = _live_settings()
    app = create_app(settings)
    with TestClient(app) as client:
        response = client.get("/health")
        body = response.json()

    assert response.status_code == 200
    assert body["status"] == "ok"
    assert body["postgresOk"] is True
    assert body["redisOk"] is True
