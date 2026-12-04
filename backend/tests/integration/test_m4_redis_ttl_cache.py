"""Integration tests for RedisTtlCache against live Redis."""

import os
from uuid import uuid4

import pytest
from redis import Redis

from resume_screening.infrastructure.cache import RedisTtlCache


def _live_redis_url() -> str:
    redis_url = os.environ.get("REDIS_URL")
    if not redis_url:
        pytest.skip("REDIS_URL required for integration tests")
    return redis_url


@pytest.mark.integration
def test_redis_ttl_cache_roundtrip_and_expiry() -> None:
    client = Redis.from_url(_live_redis_url(), decode_responses=True)
    cache = RedisTtlCache(client)
    key = f"test:m4:{uuid4().hex}"

    try:
        assert cache.get(key) is None
        cache.set(key, '{"status":"ok"}', ttl_seconds=30)
        assert cache.get(key) == '{"status":"ok"}'
        ttl = client.ttl(key)
        assert isinstance(ttl, int) and 0 < ttl <= 30
    finally:
        client.delete(key)
        client.close()
