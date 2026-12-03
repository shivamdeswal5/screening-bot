from collections.abc import Iterator

from fastapi import FastAPI
from fastapi.testclient import TestClient
from redis.exceptions import RedisError
from sqlalchemy.exc import OperationalError

from resume_screening.config.settings import Settings
from resume_screening.interfaces.api.dependencies import (
    get_current_context,
    get_db_session,
    get_redis_client,
)
from resume_screening.main import create_app


class _FakeSession:
    def __init__(self, should_fail: bool = False) -> None:
        self._should_fail = should_fail

    def execute(self, _statement: object) -> None:
        if self._should_fail:
            raise OperationalError("SELECT 1", {}, Exception("db down"))


class _FakeRedis:
    def __init__(self, should_fail: bool = False) -> None:
        self._should_fail = should_fail

    def ping(self) -> bool:
        if self._should_fail:
            raise RedisError("redis down")
        return True


def _build_test_app(
    settings: Settings,
    *,
    db_fail: bool = False,
    redis_fail: bool = False,
) -> FastAPI:
    app = create_app(settings)

    def _override_db() -> Iterator[_FakeSession]:
        yield _FakeSession(should_fail=db_fail)

    def _override_redis() -> _FakeRedis:
        return _FakeRedis(should_fail=redis_fail)

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_redis_client] = _override_redis
    return app


def test_health_returns_200_and_camel_case_when_dependencies_ok(
    unit_settings: Settings,
) -> None:
    app = _build_test_app(unit_settings)
    client = TestClient(app)

    response = client.get("/health")
    body = response.json()

    assert response.status_code == 200
    assert body["status"] == "ok"
    assert body["postgresOk"] is True
    assert body["redisOk"] is True
    assert "timestamp" in body


def test_health_returns_503_when_postgres_fails(
    unit_settings: Settings,
) -> None:
    app = _build_test_app(unit_settings, db_fail=True)
    client = TestClient(app)

    response = client.get("/health")
    body = response.json()

    assert response.status_code == 503
    assert body["status"] == "unhealthy"
    assert body["postgresOk"] is False
    assert body["redisOk"] is True


def test_health_returns_503_when_redis_fails(
    unit_settings: Settings,
) -> None:
    app = _build_test_app(unit_settings, redis_fail=True)
    client = TestClient(app)

    response = client.get("/health")
    body = response.json()

    assert response.status_code == 503
    assert body["status"] == "unhealthy"
    assert body["postgresOk"] is True
    assert body["redisOk"] is False


def test_get_current_context_returns_default_tenant(
    unit_settings: Settings,
) -> None:
    context = get_current_context(unit_settings)

    assert context.tenant_id == "zemonk"
    assert context.user_id == "hr-default"
