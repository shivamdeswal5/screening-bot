"""Unit tests for LocalFileStorage, HR overrides, and retention cleanup."""

from pathlib import Path

import pytest

from resume_screening.application.ports import StoredFileNotFoundError
from resume_screening.infrastructure.storage import LocalFileStorage


def test_local_file_storage_roundtrip_and_traversal_guard(
    tmp_path: Path,
) -> None:
    storage = LocalFileStorage(tmp_path)
    key = "zemonk/job-123/source.xlsx"

    stored_key = storage.put_bytes(key, b"excel-bytes")
    assert stored_key == key
    assert storage.get_bytes(key) == b"excel-bytes"

    storage.delete(key)
    with pytest.raises(StoredFileNotFoundError):
        storage.get_bytes(key)
    assert not (tmp_path / "zemonk").exists()

    with pytest.raises(ValueError, match="Invalid storage key"):
        storage.put_bytes("../escape.xlsx", b"bad")
    with pytest.raises(ValueError, match="empty"):
        storage.put_bytes("   ", b"bad")
