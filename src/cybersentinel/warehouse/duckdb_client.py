from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator

import duckdb
import pandas as pd

from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)


class DuckDBClient:
    """Client DuckDB local avec support des fichiers Parquet locaux et S3/MinIO."""

    def __init__(
        self,
        db_path: str = ":memory:",
        minio_endpoint: str | None = None,
        minio_access_key: str | None = None,
        minio_secret_key: str | None = None,
    ) -> None:
        self._db_path = db_path
        self._conn: duckdb.DuckDBPyConnection | None = None
        self._minio_endpoint = minio_endpoint
        self._minio_access_key = minio_access_key
        self._minio_secret_key = minio_secret_key

    def connect(self) -> None:
        self._conn = duckdb.connect(self._db_path)
        self._conn.execute("INSTALL httpfs; LOAD httpfs;")
        if self._minio_endpoint:
            self._conn.execute(f"""
                SET s3_endpoint='{self._minio_endpoint.replace("http://", "").replace("https://", "")}';
                SET s3_access_key_id='{self._minio_access_key}';
                SET s3_secret_access_key='{self._minio_secret_key}';
                SET s3_use_ssl=false;
                SET s3_url_style='path';
            """)
        logger.info("DuckDB connecté : %s", self._db_path)

    def disconnect(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None

    @property
    def conn(self) -> duckdb.DuckDBPyConnection:
        if self._conn is None:
            self.connect()
        return self._conn  # type: ignore[return-value]

    def query(self, sql: str, params: list[Any] | None = None) -> pd.DataFrame:
        result = self.conn.execute(sql, params or [])
        return result.df()

    def execute(self, sql: str) -> None:
        self.conn.execute(sql)

    def read_parquet(self, path_or_glob: str) -> pd.DataFrame:
        return self.query(f"SELECT * FROM read_parquet('{path_or_glob}')")

    def register_parquet(self, table_name: str, path_or_glob: str) -> None:
        self.conn.execute(f"CREATE OR REPLACE VIEW {table_name} AS SELECT * FROM read_parquet('{path_or_glob}')")
        logger.info("Vue DuckDB créée : %s → %s", table_name, path_or_glob)

    def save_parquet(self, df: pd.DataFrame, path: str | Path) -> None:
        self.conn.register("_tmp_export", df)
        self.conn.execute(f"COPY _tmp_export TO '{path}' (FORMAT PARQUET, CODEC 'SNAPPY')")
        logger.info("DuckDB export Parquet : %s (%d lignes)", path, len(df))

    def __enter__(self) -> "DuckDBClient":
        self.connect()
        return self

    def __exit__(self, *_: Any) -> None:
        self.disconnect()
