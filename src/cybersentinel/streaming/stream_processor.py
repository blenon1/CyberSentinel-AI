from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from cybersentinel.connectors import get_storage_client
from cybersentinel.connectors.mongo_connector import MongoConnector
from cybersentinel.core.config import get_settings
from cybersentinel.core.logger import get_logger
from cybersentinel.streaming.kafka_consumer import KafkaConsumerService
from cybersentinel.streaming.kafka_producer import KafkaProducerService

logger = get_logger(__name__)


class StreamProcessor:
    """Lit le topic raw, enrichit les événements et les stocke dans Mongo + MinIO."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._storage = get_storage_client(zone="datalake")
        self._mongo = MongoConnector(self._settings.mongo)
        self._producer = KafkaProducerService()
        self._consumer = KafkaConsumerService()
        self._buffer: list[dict[str, Any]] = []
        self._buffer_size = 500

    def _enrich(self, event: dict[str, Any]) -> dict[str, Any]:
        event["processed_at"] = datetime.now(timezone.utc).isoformat()
        event["risk_level"] = self._compute_risk(event)
        return event

    @staticmethod
    def _compute_risk(event: dict[str, Any]) -> str:
        if not event.get("is_attack"):
            return "LOW"
        label = str(event.get("label", ""))
        high_risk = {"DDoS", "DoS Hulk", "DoS GoldenEye", "DoS slowloris"}
        return "HIGH" if label in high_risk else "MEDIUM"

    def _flush_buffer(self) -> None:
        if not self._buffer:
            return
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        key = f"bronze/stream/{ts}.json"
        self._storage.upload_bytes(
            json.dumps(self._buffer, default=str).encode(),
            key,
            content_type="application/json",
        )
        with self._mongo as mongo:
            mongo.insert_many("processed_logs", self._buffer)
        logger.info("Buffer flush : %d événements → MinIO (%s) + Mongo", len(self._buffer), key)
        self._buffer.clear()

    def _handle_event(self, event: dict[str, Any]) -> None:
        enriched = self._enrich(event)
        self._producer.publish(enriched, topic=self._settings.kafka.topic_processed)
        self._buffer.append(enriched)
        if len(self._buffer) >= self._buffer_size:
            self._flush_buffer()

    def run(self, max_messages: int | None = None) -> int:
        self._consumer.subscribe()
        try:
            return self._consumer.consume(self._handle_event, max_messages=max_messages)
        finally:
            self._flush_buffer()
            self._producer.flush()
