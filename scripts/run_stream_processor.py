#!/usr/bin/env python
"""Consomme le topic Kafka cybersentinel.logs.raw, enrichit et stocke dans MinIO + Mongo."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from cybersentinel.core.logger import get_logger
from cybersentinel.streaming.stream_processor import StreamProcessor

logger = get_logger("run_stream_processor")


def main() -> None:
    logger.info("StreamProcessor démarré — en attente de messages Kafka...")
    processor = StreamProcessor()
    total = processor.run()
    logger.info("StreamProcessor terminé : %d messages traités", total)


if __name__ == "__main__":
    main()
