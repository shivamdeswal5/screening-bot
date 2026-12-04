"""Caching adapters."""

from resume_screening.infrastructure.cache.redis_ttl_cache import RedisTtlCache

__all__ = ["RedisTtlCache"]
