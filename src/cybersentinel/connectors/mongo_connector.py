from __future__ import annotations

from typing import Any

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from cybersentinel.core.config import MongoSettings
from cybersentinel.core.exceptions import ConnectionError
from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)


class MongoConnector:
    """Wrapper MongoDB avec helper d'insertion et de requête."""

    def __init__(self, settings: MongoSettings) -> None:
        self._uri = settings.uri
        self._db_name = settings.db
        self._client: MongoClient | None = None
        self._db: Database | None = None

    def connect(self) -> None:
        try:
            self._client = MongoClient(self._uri, serverSelectionTimeoutMS=5000)
            self._client.admin.command("ping")
            self._db = self._client[self._db_name]
            logger.info("MongoDB connecté : %s / %s", self._uri, self._db_name)
        except Exception as exc:
            raise ConnectionError(f"MongoDB connexion échouée: {exc}") from exc

    def disconnect(self) -> None:
        if self._client:
            self._client.close()
            logger.info("MongoDB déconnecté")

    @property
    def db(self) -> Database:
        if self._db is None:
            self.connect()
        return self._db  # type: ignore[return-value]

    def collection(self, name: str) -> Collection:
        return self.db[name]

    def insert_one(self, collection: str, document: dict[str, Any]) -> str:
        result = self.collection(collection).insert_one(document)
        return str(result.inserted_id)

    def insert_many(self, collection: str, documents: list[dict[str, Any]]) -> int:
        result = self.collection(collection).insert_many(documents)
        return len(result.inserted_ids)

    def find(
        self,
        collection: str,
        query: dict[str, Any] | None = None,
        limit: int = 0,
    ) -> list[dict[str, Any]]:
        cursor = self.collection(collection).find(query or {}, {"_id": 0}).limit(limit)
        return list(cursor)

    def count(self, collection: str, query: dict[str, Any] | None = None) -> int:
        return self.collection(collection).count_documents(query or {})

    def __enter__(self) -> "MongoConnector":
        self.connect()
        return self

    def __exit__(self, *_: Any) -> None:
        self.disconnect()
