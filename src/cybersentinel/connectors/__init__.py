from __future__ import annotations

from typing import Literal

from cybersentinel.core.config import StorageSettings
from cybersentinel.core.exceptions import ConfigurationError

from .storage_client import StorageClient


def get_storage_client(
    zone: Literal["datalake", "warehouse"] = "datalake",
    settings: StorageSettings | None = None,
) -> StorageClient:
    """Factory : retourne un StorageClient pour la zone *datalake* ou *warehouse*.

    - ``datalake``  -> bucket ``cybersentinel-datalake``  (bronze/ silver/ quarantine/)
    - ``warehouse`` -> bucket ``cybersentinel-warehouse`` (gold/ marts/ models/)
    """
    from cybersentinel.core.config import get_settings

    cfg = settings or get_settings().storage
    bucket = cfg.datalake_bucket if zone == "datalake" else cfg.warehouse_bucket

    if cfg.backend == "minio":
        from .minio_connector import MinioStorageClient
        return MinioStorageClient(cfg, bucket_name=bucket)
    elif cfg.backend == "s3":
        from .s3_connector import S3StorageClient
        return S3StorageClient(cfg, bucket_name=bucket)
    else:
        raise ConfigurationError(f"STORAGE_BACKEND inconnu : {cfg.backend!r}. Valeurs : minio | s3")
