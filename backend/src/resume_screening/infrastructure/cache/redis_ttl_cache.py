"""Redis-backed implementation of the TtlCache port."""

from redis import Redis


class RedisTtlCache:
    """Short-lived Redis cache storing serialized API and link probe results."""

    def __init__(self, client: Redis) -> None:
        """Initialize with an active Redis client."""
        self._client = client

    def get(self, key: str) -> str | None:
        """Fetch a cached string value or None if absent/expired."""
        raw = self._client.get(key)
        if raw is None:
            return None
        if isinstance(raw, bytes):
            return raw.decode("utf-8")
        return str(raw)

    def set(self, key: str, value: str, *, ttl_seconds: int) -> None:
        """Store value in Redis with a positive TTL in seconds."""
        if ttl_seconds <= 0:
            msg = f"ttl_seconds must be positive, got {ttl_seconds}"
            raise ValueError(msg)
        self._client.setex(key, ttl_seconds, value)
