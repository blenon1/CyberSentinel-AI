from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Generator

import psycopg2
import psycopg2.extras

from cybersentinel.core.config import PostgresSettings
from cybersentinel.core.exceptions import ConnectionError
from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)


class PostgresConnector:
    """Thin wrapper around psycopg2 with context-manager support."""

    def __init__(self, settings: PostgresSettings) -> None:
        self._dsn = settings.dsn
        self._conn: Any = None

    def connect(self) -> None:
        try:
            self._conn = psycopg2.connect(self._dsn)
            logger.info("PostgreSQL connecté : %s", self._dsn.split("@")[-1])
        except psycopg2.OperationalError as exc:
            raise ConnectionError(f"PostgreSQL connexion échouée: {exc}") from exc

    def disconnect(self) -> None:
        if self._conn and not self._conn.closed:
            self._conn.close()
            logger.info("PostgreSQL déconnecté")

    @contextmanager
    def cursor(self) -> Generator[Any, None, None]:
        if self._conn is None or self._conn.closed:
            self.connect()
        with self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            try:
                yield cur
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def execute(self, query: str, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        with self.cursor() as cur:
            cur.execute(query, params)
            if cur.description:
                return [dict(row) for row in cur.fetchall()]
            return []

    def execute_many(self, query: str, records: list[tuple[Any, ...]]) -> None:
        with self.cursor() as cur:
            psycopg2.extras.execute_batch(cur, query, records)

    def __enter__(self) -> "PostgresConnector":
        self.connect()
        return self

    def __exit__(self, *_: Any) -> None:
        self.disconnect()
