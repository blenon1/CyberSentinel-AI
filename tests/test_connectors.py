"""Tests unitaires — couche connecteurs (StorageClient abstrait + factory)."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from cybersentinel.connectors.storage_client import StorageClient
from cybersentinel.core.config import StorageSettings
from cybersentinel.core.exceptions import ConfigurationError


class _FakeStorage(StorageClient):
    """Implémentation minimale pour tester l'interface abstraite."""

    def __init__(self) -> None:
        self._store: dict[str, bytes] = {}

    def upload_file(self, local_path, object_key):
        self._store[object_key] = Path(local_path).read_bytes()
        return object_key

    def download_file(self, object_key, local_path):
        Path(local_path).write_bytes(self._store[object_key])
        return Path(local_path)

    def list_files(self, prefix=""):
        return [k for k in self._store if k.startswith(prefix)]

    def delete_file(self, object_key):
        self._store.pop(object_key, None)

    def file_exists(self, object_key):
        return object_key in self._store

    def upload_bytes(self, data, object_key, content_type="application/octet-stream"):  # noqa: ARG002
        self._store[object_key] = data
        return object_key


class TestStorageClientInterface:
    def setup_method(self):
        self.storage = _FakeStorage()

    def test_upload_and_exists(self, tmp_path):
        f = tmp_path / "test.txt"
        f.write_text("hello")
        self.storage.upload_file(f, "raw/test.txt")
        assert self.storage.file_exists("raw/test.txt")

    def test_download(self, tmp_path):
        self.storage.upload_bytes(b"data", "raw/data.bin")
        dest = tmp_path / "out.bin"
        self.storage.download_file("raw/data.bin", dest)
        assert dest.read_bytes() == b"data"

    def test_list_files(self):
        self.storage.upload_bytes(b"a", "raw/a.parquet")
        self.storage.upload_bytes(b"b", "processed/b.parquet")
        assert self.storage.list_files("raw/") == ["raw/a.parquet"]

    def test_delete(self):
        self.storage.upload_bytes(b"x", "raw/x.json")
        self.storage.delete_file("raw/x.json")
        assert not self.storage.file_exists("raw/x.json")

    def test_not_exists(self):
        assert not self.storage.file_exists("nonexistent/key")


class TestStorageFactory:
    def test_unknown_backend_raises(self):
        from cybersentinel.connectors import get_storage_client
        # pydantic rejette les valeurs non-Literal avant get_storage_client —
        # on patch le champ pour simuler un backend inconnu en production
        settings = StorageSettings()
        object.__setattr__(settings, "backend", "unknown")  # type: ignore[arg-type]
        with pytest.raises(ConfigurationError):
            get_storage_client(settings)

    def test_minio_backend_selected(self):
        from cybersentinel.connectors import get_storage_client
        from cybersentinel.connectors.minio_connector import MinioStorageClient

        with patch.object(MinioStorageClient, "__init__", return_value=None):
            settings = StorageSettings(backend="minio")
            client = get_storage_client(settings)
            assert isinstance(client, MinioStorageClient)
