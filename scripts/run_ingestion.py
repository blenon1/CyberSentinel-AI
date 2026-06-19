#!/usr/bin/env python
"""Lance l'ingestion complète : CSV CICIDS2017 + logs simulés."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from cybersentinel.core.logger import get_logger
from cybersentinel.ingestion.ingestion_service import IngestionService

logger = get_logger("run_ingestion")


def main() -> None:
    logger.info("=== Démarrage de l'ingestion ===")
    svc = IngestionService()

    logger.info("Ingestion des CSV CICIDS2017...")
    csv_count = svc.ingest_all_csvs()
    logger.info("CSV ingérés : %d enregistrements", csv_count)

    logger.info("Ingestion de logs simulés (batch=500)...")
    sim_count = svc.ingest_simulated_batch(size=500)
    logger.info("Logs simulés ingérés : %d", sim_count)

    logger.info("=== Ingestion terminée ===")


if __name__ == "__main__":
    main()
