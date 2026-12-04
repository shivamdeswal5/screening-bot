"""File storage port for uploaded Excel workbooks."""

from typing import Protocol


class StoredFileNotFoundError(FileNotFoundError):
    """Raised when a requested storage key does not exist."""


class FileStorage(Protocol):
    """Port abstracting local disk or cloud object storage."""

    def put_bytes(self, key: str, data: bytes) -> str:
        """Store raw bytes at key and return the canonical key."""
        ...

    def get_bytes(self, key: str) -> bytes:
        """Read raw bytes stored at key, raising if missing."""
        ...

    def delete(self, key: str) -> None:
        """Delete stored object at key if present (idempotent)."""
        ...
