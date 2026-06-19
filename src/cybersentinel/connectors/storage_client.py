from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class StorageClient(ABC):
    """Abstract interface for object-storage backends (MinIO / AWS S3)."""

    @abstractmethod
    def upload_file(self, local_path: str | Path, object_key: str) -> str:
        """Upload a local file and return the object key."""

    @abstractmethod
    def download_file(self, object_key: str, local_path: str | Path) -> Path:
        """Download an object to *local_path* and return the Path."""

    @abstractmethod
    def list_files(self, prefix: str = "") -> list[str]:
        """Return a list of object keys matching *prefix*."""

    @abstractmethod
    def delete_file(self, object_key: str) -> None:
        """Delete an object by key."""

    @abstractmethod
    def file_exists(self, object_key: str) -> bool:
        """Return True if the object exists in the bucket."""

    @abstractmethod
    def upload_bytes(self, data: bytes, object_key: str, content_type: str = "application/octet-stream") -> str:
        """Upload raw bytes and return the object key."""
