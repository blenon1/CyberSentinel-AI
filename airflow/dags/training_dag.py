from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from airflow.decorators import dag, task


@dag(
    dag_id="cybersentinel_training",
    description="Entraînement des modèles ML et promotion du meilleur en Production",
    schedule="@weekly",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=15)},
    tags=["cybersentinel", "ml"],
)
def training_dag():

    @task
    def train_random_forest() -> dict[str, float]:
        from cybersentinel.ml.train_random_forest import RandomForestTrainer
        result = RandomForestTrainer().train()
        return result.to_dict()  # type: ignore[return-value]

    @task
    def train_xgboost() -> dict[str, float]:
        from cybersentinel.ml.train_xgboost import XGBoostTrainer
        result = XGBoostTrainer().train()
        return result.to_dict()  # type: ignore[return-value]

    @task
    def train_lightgbm() -> dict[str, float]:
        from cybersentinel.ml.train_lightgbm import LightGBMTrainer
        result = LightGBMTrainer().train()
        return result.to_dict()  # type: ignore[return-value]

    @task
    def train_isolation_forest() -> dict[str, float]:
        from cybersentinel.ml.train_isolation_forest import IsolationForestTrainer
        result = IsolationForestTrainer().train()
        return result.to_dict()  # type: ignore[return-value]

    @task
    def promote_best_model(rf: Any, xgb: Any, lgbm: Any, iso: Any) -> str:
        from cybersentinel.ml.evaluate import EvaluationResult
        from cybersentinel.ml.model_registry import ModelRegistry

        results = []
        for metrics_dict in [rf, xgb, lgbm, iso]:
            r = EvaluationResult(
                model_name=str(metrics_dict.get("model_name", "unknown")),
                accuracy=float(metrics_dict.get("accuracy", 0)),
                precision=float(metrics_dict.get("precision", 0)),
                recall=float(metrics_dict.get("recall", 0)),
                f1=float(metrics_dict.get("f1", 0)),
                roc_auc=float(metrics_dict.get("roc_auc", 0)),
                confusion_matrix=[],
                classification_report="",
            )
            results.append(r)

        registry = ModelRegistry()
        return registry.promote_best_model(results)

    rf = train_random_forest()
    xgb = train_xgboost()
    lgbm = train_lightgbm()
    iso = train_isolation_forest()
    promote_best_model(rf, xgb, lgbm, iso)


training_dag()
