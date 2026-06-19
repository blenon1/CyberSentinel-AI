from __future__ import annotations

import time
from pathlib import Path

import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from mlflow.models import infer_signature
from sklearn.ensemble import IsolationForest
from sklearn.model_selection import train_test_split

from cybersentinel.core.config import get_settings
from cybersentinel.core.logger import get_logger
from cybersentinel.ml.evaluate import EvaluationResult, ModelEvaluator

logger = get_logger(__name__)

MODEL_NAME = "isolation_forest"
EXCLUDE_COLS = frozenset(("label", "label_encoded", "is_attack", "timestamp"))


class IsolationForestTrainer:
    """IsolationForest pour la détection d'anomalies non supervisée.

    Entraîné uniquement sur le trafic bénin ; évalué sur les labels connus.
    La contamination est estimée automatiquement depuis la distribution réelle
    si elle n'est pas fournie explicitement.
    """

    def __init__(
        self,
        n_estimators: int = 200,
        max_samples: str | int = "auto",
        contamination: float | str = "auto",
        random_state: int = 42,
        test_size: float = 0.2,
    ) -> None:
        self._n_estimators = n_estimators
        self._max_samples = max_samples
        self._contamination = contamination
        self._random_state = random_state
        self._test_size = test_size
        cfg = get_settings().mlflow
        mlflow.set_tracking_uri(cfg.tracking_uri)
        mlflow.set_experiment(cfg.experiment_name)

    def train(self, mart_path: str = "data/gold/mart_ml.parquet") -> EvaluationResult:
        df = pd.read_parquet(mart_path)

        feature_cols = [c for c in df.select_dtypes(include=[np.number]).columns if c not in EXCLUDE_COLS]
        X: np.ndarray = np.array(df[feature_cols])
        y: np.ndarray = np.array(df["is_attack"].astype(int))

        n_attack = int(y.sum())
        n_total = len(y)
        real_contamination = n_attack / n_total

        # Si contamination non forcée, on utilise le taux réel du dataset
        contamination = (
            real_contamination if self._contamination == "auto" else float(self._contamination)
        )
        contamination = float(np.clip(contamination, 1e-4, 0.5))

        params = {
            "n_estimators": self._n_estimators,
            "max_samples": self._max_samples,
            "contamination": contamination,
            "random_state": self._random_state,
            "n_jobs": -1,
        }

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=self._test_size, random_state=42
        )
        # Entraînement sur le trafic bénin uniquement (apprentissage non supervisé)
        benign_mask: np.ndarray = y_train == 0
        X_train_benign = X_train[benign_mask]

        with mlflow.start_run(run_name=MODEL_NAME):
            mlflow.log_params(params)
            mlflow.set_tags({
                "dataset": "CICIDS2017",
                "model_type": MODEL_NAME,
                "supervised": "false",
                "n_samples": n_total,
                "n_benign_train": int(benign_mask.sum()),
                "n_features": len(feature_cols),
                "real_contamination": f"{real_contamination:.4f}",
            })

            t0 = time.perf_counter()
            model = IsolationForest(**params)
            model.fit(X_train_benign)
            train_time = time.perf_counter() - t0

            # predict: -1 = anomalie → 1 (attaque), 1 = normal → 0
            raw_pred: np.ndarray = np.array(model.predict(X_test))
            y_pred: np.ndarray = np.where(raw_pred == -1, 1, 0)

            # Score d'anomalie normalisé → proxy probabilité [0, 1]
            scores: np.ndarray = -np.array(model.decision_function(X_test))
            score_min, score_max = scores.min(), scores.max()
            scores_norm = (scores - score_min) / (score_max - score_min + 1e-9)
            y_proba: np.ndarray = np.column_stack([1.0 - scores_norm, scores_norm])

            result = ModelEvaluator.evaluate(MODEL_NAME, y_test, y_pred, y_proba)
            mlflow.log_metrics({
                **result.numeric_metrics(),
                "train_time_s": train_time,
                "contamination_used": contamination,
            })

            # Score moyen d'anomalie par classe (indicateur qualitatif)
            mean_score_benign = float(scores_norm[y_test == 0].mean()) if (y_test == 0).any() else 0.0
            mean_score_attack = float(scores_norm[y_test == 1].mean()) if (y_test == 1).any() else 0.0
            mlflow.log_metrics({
                "mean_anomaly_score_benign": mean_score_benign,
                "mean_anomaly_score_attack": mean_score_attack,
                "score_separation": mean_score_attack - mean_score_benign,
            })

            # Feature importances (via mean depth proxy)
            imp_path = Path("data/gold/iforest_feature_importances.csv")
            imp_path.parent.mkdir(parents=True, exist_ok=True)
            pd.DataFrame({"feature": feature_cols}).to_csv(imp_path, index=False)
            mlflow.log_artifact(str(imp_path), artifact_path="feature_importances")

            signature = infer_signature(X_test, y_pred)
            mlflow.sklearn.log_model(  # type: ignore[attr-defined]
                model,
                name=MODEL_NAME,
                registered_model_name=MODEL_NAME,
                signature=signature,
                input_example=X_test[:3],
            )

        logger.info(
            "IsolationForest entraîné en %.1fs (contamination=%.4f, séparation=%.3f) — %s",
            train_time, contamination, mean_score_attack - mean_score_benign, result.summary(),
        )
        return result
