#!/usr/bin/env python
"""Lance le pipeline ETL complet : raw → processed → gold → marts."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from cybersentinel.core.logger import get_logger
from cybersentinel.etl.raw_to_processed import RawToProcessedPipeline
from cybersentinel.etl.processed_to_gold import ProcessedToGoldPipeline
from cybersentinel.warehouse.mart_ml_builder import MartMLBuilder
from cybersentinel.warehouse.mart_business_builder import MartBusinessBuilder

logger = get_logger("run_etl")


def main() -> None:
    logger.info("=== Démarrage ETL ===")

    logger.info("Étape 1/4 : raw → processed")
    processed_keys = RawToProcessedPipeline().run()
    logger.info("%d fichiers processed produits", len(processed_keys))
    if not processed_keys:
        logger.warning("Aucune donnée à traiter — ETL terminé (attendez l'ingestion)")
        return

    logger.info("Étape 2/4 : processed → gold")
    gold_keys = ProcessedToGoldPipeline().run()
    logger.info("%d fichiers gold produits", len(gold_keys))
    if not gold_keys:
        logger.warning("Aucune donnée gold produite — ETL terminé")
        return

    logger.info("Étape 3/4 : construction mart_ml")
    ml_path = MartMLBuilder().build()
    logger.info("mart_ml → %s", ml_path)

    logger.info("Étape 4/4 : construction mart_business")
    biz_path = MartBusinessBuilder().build(ml_path)
    logger.info("mart_business → %s", biz_path)

    logger.info("=== ETL terminé ===")


if __name__ == "__main__":
    main()
