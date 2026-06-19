from __future__ import annotations

import io
from pathlib import Path

from minio import Minio
from minio.error import S3Error

from cybersentinel.connectors.storage_client import StorageClient
from cybersentinel.core.config import StorageSettings
from cybersentinel.core.exceptions import StorageError
from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)


class MinioStorageClient(StorageClient):
    """StorageClient implementation backed by a MinIO server."""

    def __init__(self, settings: StorageSettings, bucket_name: str | None = None) -> None:
        endpoint = settings.minio_endpoint.replace("http://", "").replace("https://", "")
        self._client = Minio(
            endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        self._bucket = bucket_name or settings.datalake_bucket
        self._ensure_bucket()

    def _ensure_bucket(self) -> None:
        try:
            if not self._client.bucket_exists(self._bucket):
                self._client.make_bucket(self._bucket)
                logger.info("Bucket créé : %s", self._bucket)
        except S3Error as exc:
            raise StorageError(f"Impossible de créer le bucket {self._bucket}: {exc}") from exc

    def upload_file(self, local_path: str | Path, object_key: str) -> str:
        try:
            self._client.fput_object(self._bucket, object_key, str(local_path))
            logger.debug("Fichier uploadé → %s/%s", self._bucket, object_key)
            return object_key
        except S3Error as exc:
            raise StorageError(f"Upload échoué pour {object_key}: {exc}") from exc

    def download_file(self, object_key: str, local_path: str | Path) -> Path:
        dest = Path(local_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._client.fget_object(self._bucket, object_key, str(dest))
            return dest
        except S3Error as exc:
            raise StorageError(f"Download échoué pour {object_key}: {exc}") from exc

    def list_files(self, prefix: str = "") -> list[str]:
        try:
            objects = self._client.list_objects(self._bucket, prefix=prefix, recursive=True)
            return [obj.object_name for obj in objects]
        except S3Error as exc:
            raise StorageError(f"list_files échoué (prefix={prefix}): {exc}") from exc

    def delete_file(self, object_key: str) -> None:
        try:
            self._client.remove_object(self._bucket, object_key)
        except S3Error as exc:
            raise StorageError(f"delete_file échoué pour {object_key}: {exc}") from exc

    def file_exists(self, object_key: str) -> bool:
        try:
            self._client.stat_object(self._bucket, object_key)
            return True
        except S3Error:
            return False

    def upload_bytes(self, data: bytes, object_key: str, content_type: str = "application/octet-stream") -> str:
        try:
            self._client.put_object(
                self._bucket, object_key, io.BytesIO(data), length=len(data), content_type=content_type
            )
            return object_key
        except S3Error as exc:
            raise StorageError(f"upload_bytes échoué pour {object_key}: {exc}") from exc
