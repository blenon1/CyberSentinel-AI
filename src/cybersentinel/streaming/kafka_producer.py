from __future__ import annotations

import json
from typing import Any

from confluent_kafka import Producer

from cybersentinel.core.config import KafkaSettings, get_settings
from cybersentinel.core.exceptions import ConnectionError
from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)


class KafkaProducerService:
    """Publie des événements JSON dans un topic Kafka."""

    def __init__(self, settings: KafkaSettings | None = None) -> None:
        cfg = settings or get_settings().kafka
        self._topic = cfg.topic_raw
        try:
            self._producer = Producer({"bootstrap.servers": cfg.bootstrap_servers})
        except Exception as exc:
            raise ConnectionError(f"Kafka producer init échoué: {exc}") from exc

    def _delivery_report(self, err: Any, msg: Any) -> None:
        if err:
            logger.error("Kafka delivery error : %s", err)
        else:
            logger.debug("Message livré → %s [partition %d] @ offset %d", msg.topic(), msg.partition(), msg.offset())

    def publish(self, event: dict[str, Any], topic: str | None = None) -> None:
        target = topic or self._topic
        payload = json.dumps(event, default=str).encode("utf-8")
        self._producer.produce(target, value=payload, callback=self._delivery_report)
        self._producer.poll(0)

    def publish_batch(self, events: list[dict[str, Any]], topic: str | None = None) -> int:
        for event in events:
            self.publish(event, topic)
        remaining = self._producer.flush(timeout=10)
        if remaining > 0:
            logger.warning("%d messages non livrés après flush", remaining)
        logger.info("%d événements publiés dans %s", len(events), topic or self._topic)
        return len(events)

    def flush(self, timeout: float = 10.0) -> None:
        self._producer.flush(timeout=timeout)
