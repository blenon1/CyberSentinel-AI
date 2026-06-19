from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from cybersentinel.connectors.storage_client import StorageClient
from cybersentinel.core.config import StorageSettings
from cybersentinel.core.exceptions import StorageError
from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)


class S3StorageClient(StorageClient):
    """StorageClient implementation backed by AWS S3."""

    def __init__(self, settings: StorageSettings, bucket_name: str | None = None) -> None:
        self._bucket = bucket_name or settings.datalake_bucket
        session = boto3.Session(
            aws_access_key_id=settings.aws_access_key_id or None,
            aws_secret_access_key=settings.aws_secret_access_key or None,
            region_name=settings.aws_region,
        )
        self._s3: Any = session.client("s3")

    def _wrap(self, exc: Exception, msg: str) -> StorageError:
        return StorageError(f"{msg}: {exc}")

    def upload_file(self, local_path: str | Path, object_key: str) -> str:
        try:
            self._s3.upload_file(str(local_path), self._bucket, object_key)
            logger.debug("S3 upload → s3://%s/%s", self._bucket, object_key)
            return object_key
        except (BotoCoreError, ClientError) as exc:
            raise self._wrap(exc, f"S3 upload échoué pour {object_key}") from exc

    def download_file(self, object_key: str, local_path: str | Path) -> Path:
        dest = Path(local_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._s3.download_file(self._bucket, object_key, str(dest))
            return dest
        except (BotoCoreError, ClientError) as exc:
            raise self._wrap(exc, f"S3 download échoué pour {object_key}") from exc

    def list_files(self, prefix: str = "") -> list[str]:
        try:
            paginator = self._s3.get_paginator("list_objects_v2")
            keys: list[str] = []
            for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
                for obj in page.get("Contents", []):
                    keys.append(obj["Key"])
            return keys
        except (BotoCoreError, ClientError) as exc:
            raise self._wrap(exc, f"S3 list échoué (prefix={prefix})") from exc

    def delete_file(self, object_key: str) -> None:
        try:
            self._s3.delete_object(Bucket=self._bucket, Key=object_key)
        except (BotoCoreError, ClientError) as exc:
            raise self._wrap(exc, f"S3 delete échoué pour {object_key}") from exc

    def file_exists(self, object_key: str) -> bool:
        try:
            self._s3.head_object(Bucket=self._bucket, Key=object_key)
            return True
        except ClientError:
            return False

    def upload_bytes(self, data: bytes, object_key: str, content_type: str = "application/octet-stream") -> str:
        try:
            self._s3.put_object(
                Bucket=self._bucket,
                Key=object_key,
                Body=io.BytesIO(data),
                ContentType=content_type,
            )
            return object_key
        except (BotoCoreError, ClientError) as exc:
            raise self._wrap(exc, f"S3 upload_bytes échoué pour {object_key}") from exc
