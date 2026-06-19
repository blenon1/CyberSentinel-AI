#!/usr/bin/env python
"""Publie des logs simulés dans le topic Kafka cybersentinel.logs.raw en continu."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from cybersentinel.core.logger import get_logger
from cybersentinel.ingestion.log_simulator import LogSimulator
from cybersentinel.streaming.kafka_producer import KafkaProducerService

logger = get_logger("run_stream_producer")


def main(batch_size: int = 50, interval_s: float = 2.0) -> None:
    simulator = LogSimulator()
    producer = KafkaProducerService()
    logger.info("Producteur Kafka démarré — batch=%d, interval=%.1fs", batch_size, interval_s)
    try:
        while True:
            events = simulator.generate_batch(batch_size)
            n = producer.publish_batch(events)
            logger.info("%d événements publiés → cybersentinel.logs.raw", n)
            time.sleep(interval_s)
    except KeyboardInterrupt:
        logger.info("Producteur arrêté manuellement")
    finally:
        producer.flush()


if __name__ == "__main__":
    main()
