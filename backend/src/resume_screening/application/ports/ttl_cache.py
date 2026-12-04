"""Key-value TTL cache port for short-lived external API/link responses."""

from typing import Protocol


class TtlCache(Protocol):
    """Lightweight string cache with explicit expiration in seconds."""

    def get(self, key: str) -> str | None:
        """Fetch a cached string value by key, or None if missing/expired."""
        ...

    def set(self, key: str, value: str, *, ttl_seconds: int) -> None:
        """Store a string value with a positive TTL in seconds."""
        ...
