from __future__ import annotations

import json
from typing import Any, Callable

from confluent_kafka import Consumer, KafkaError, KafkaException

from cybersentinel.core.config import KafkaSettings, get_settings
from cybersentinel.core.exceptions import ConnectionError
from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)


class KafkaConsumerService:
    """Consomme des messages JSON depuis un topic Kafka."""

    def __init__(self, settings: KafkaSettings | None = None) -> None:
        cfg = settings or get_settings().kafka
        self._topic = cfg.topic_raw
        try:
            self._consumer = Consumer({
                "bootstrap.servers": cfg.bootstrap_servers,
                "group.id": cfg.group_id,
                "auto.offset.reset": "earliest",
                "enable.auto.commit": False,
            })
        except Exception as exc:
            raise ConnectionError(f"Kafka consumer init échoué: {exc}") from exc

    def subscribe(self, topics: list[str] | None = None) -> None:
        self._consumer.subscribe(topics or [self._topic])
        logger.info("Kafka consumer souscrit aux topics : %s", topics or [self._topic])

    def consume(
        self,
        handler: Callable[[dict[str, Any]], None],
        max_messages: int | None = None,
        timeout: float = 1.0,
    ) -> int:
        """Consomme des messages en appelant *handler* pour chacun. Retourne le nombre traité."""
        count = 0
        try:
            while max_messages is None or count < max_messages:
                msg = self._consumer.poll(timeout=timeout)
                if msg is None:
                    continue
                err = msg.error()
                if err:
                    if err.code() == KafkaError._PARTITION_EOF:
                        logger.debug("Fin de partition atteinte")
                        continue
                    raise KafkaException(err)

                raw = msg.value()
                if raw is None:
                    continue
                event: dict[str, Any] = json.loads(raw.decode("utf-8"))
                handler(event)
                self._consumer.commit(message=msg, asynchronous=False)
                count += 1

        except KeyboardInterrupt:
            logger.info("Consommation interrompue par l'utilisateur")
        finally:
            self.close()

        return count

    def close(self) -> None:
        self._consumer.close()
        logger.info("Kafka consumer fermé")
