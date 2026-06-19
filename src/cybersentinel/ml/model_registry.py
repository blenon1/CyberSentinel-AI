from __future__ import annotations

from typing import Any

import mlflow
from mlflow.tracking import MlflowClient

from cybersentinel.core.config import get_settings
from cybersentinel.core.exceptions import ModelNotFoundError
from cybersentinel.core.logger import get_logger
from cybersentinel.ml.evaluate import EvaluationResult, ModelEvaluator

logger = get_logger(__name__)

_PRODUCTION_ALIAS = "production"


class ModelRegistry:
    """Interface avec le Model Registry MLflow : promotion, chargement, comparaison."""

    def __init__(self) -> None:
        cfg = get_settings().mlflow
        mlflow.set_tracking_uri(cfg.tracking_uri)
        self._client = MlflowClient()
        self._experiment_name = cfg.experiment_name
        self._registered_model = cfg.registered_model_name

    def promote_best_model(self, results: list[EvaluationResult]) -> str:
        """Compare les résultats et promeut le meilleur modèle via alias 'production'."""
        best = ModelEvaluator.compare(results)
        model_name = best.model_name

        versions = self._client.search_model_versions(f"name='{model_name}'")
        if not versions:
            raise ModelNotFoundError(f"Aucune version trouvée pour le modèle '{model_name}'")

        latest_version = max(versions, key=lambda v: int(v.version))

        # MLflow 3.x : aliases remplacent les stages (Production/Staging supprimés)
        self._client.set_registered_model_alias(
            name=model_name,
            alias=_PRODUCTION_ALIAS,
            version=latest_version.version,
        )
        logger.info(
            "Modèle promu (@production) : %s v%s (F1=%.4f)",
            model_name, latest_version.version, best.f1,
        )
        return model_name

    def load_production_model(self, model_name: str | None = None) -> Any:
        """Charge le modèle avec l'alias 'production' depuis MLflow."""
        name = model_name or self._registered_model
        uri = f"models:/{name}@{_PRODUCTION_ALIAS}"
        try:
            model = mlflow.pyfunc.load_model(uri)
            logger.info("Modèle chargé : %s", uri)
            return model
        except Exception as exc:
            raise ModelNotFoundError(f"Impossible de charger {uri}: {exc}") from exc

    def list_production_models(self) -> list[dict[str, str]]:
        results = []
        for rm in self._client.search_registered_models():
            try:
                mv = self._client.get_model_version_by_alias(rm.name, _PRODUCTION_ALIAS)
                results.append({
                    "name": mv.name,
                    "version": mv.version,
                    "run_id": mv.run_id,
                    "stage": "production",
                })
            except Exception:
                pass
        return results

    def get_run_metrics(self, run_id: str) -> dict[str, float]:
        run = self._client.get_run(run_id)
        return dict(run.data.metrics)
