#!/usr/bin/env python
"""Entraîne tous les modèles ML et promeut le meilleur en Production."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from cybersentinel.core.logger import get_logger
from cybersentinel.ml.train_random_forest import RandomForestTrainer
from cybersentinel.ml.train_xgboost import XGBoostTrainer
from cybersentinel.ml.train_lightgbm import LightGBMTrainer
from cybersentinel.ml.train_isolation_forest import IsolationForestTrainer
from cybersentinel.ml.evaluate import ModelEvaluator
from cybersentinel.ml.model_registry import ModelRegistry

logger = get_logger("run_training")


def main() -> None:
    logger.info("=== Démarrage entraînement ===")

    results = []
    for TrainerClass in [RandomForestTrainer, XGBoostTrainer, LightGBMTrainer, IsolationForestTrainer]:
        logger.info("Entraînement : %s", TrainerClass.__name__)
        result = TrainerClass().train()
        results.append(result)
        logger.info(result.summary())

    df_compare = ModelEvaluator.to_dataframe(results)
    logger.info("\n%s", df_compare.to_string(index=False))

    best_model = ModelRegistry().promote_best_model(results)
    logger.info("Meilleur modèle promu en Production : %s", best_model)
    logger.info("=== Entraînement terminé ===")


if __name__ == "__main__":
    main()
