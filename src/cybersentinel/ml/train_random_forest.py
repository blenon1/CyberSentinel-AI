from __future__ import annotations

import time
from pathlib import Path

import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from mlflow.models import infer_signature
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

from cybersentinel.core.config import get_settings
from cybersentinel.core.logger import get_logger
from cybersentinel.ml.evaluate import EvaluationResult, ModelEvaluator

logger = get_logger(__name__)

MODEL_NAME = "random_forest"
EXCLUDE_COLS = frozenset(("label", "label_encoded", "is_attack", "timestamp"))


class RandomForestTrainer:
    """Entraîne un RandomForest sur mart_ml.parquet avec tracking MLflow.

    Gère le déséquilibre de classes (CICIDS2017) via class_weight='balanced'.
    Logue les importances de features comme artefact CSV.
    """

    def __init__(
        self,
        n_estimators: int = 200,
        max_depth: int | None = None,
        min_samples_leaf: int = 2,
        random_state: int = 42,
        test_size: float = 0.2,
        cv_folds: int = 0,
    ) -> None:
        self._params = {
            "n_estimators": n_estimators,
            "max_depth": max_depth,
            "min_samples_leaf": min_samples_leaf,
            "class_weight": "balanced",
            "random_state": random_state,
            "n_jobs": -1,
        }
        self._test_size = test_size
        self._cv_folds = cv_folds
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
        class_ratio = n_attack / n_total

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=self._test_size, random_state=42, stratify=y
        )

        with mlflow.start_run(run_name=MODEL_NAME):
            mlflow.log_params(self._params)
            mlflow.set_tags({
                "dataset": "CICIDS2017",
                "model_type": MODEL_NAME,
                "n_samples": n_total,
                "n_features": len(feature_cols),
                "attack_ratio": f"{class_ratio:.3f}",
            })

            t0 = time.perf_counter()
            model = RandomForestClassifier(**self._params)
            model.fit(X_train, y_train)
            train_time = time.perf_counter() - t0

            y_pred = model.predict(X_test)
            y_proba: np.ndarray = model.predict_proba(X_test)

            result = ModelEvaluator.evaluate(MODEL_NAME, y_test, y_pred, y_proba)
            mlflow.log_metrics({**result.numeric_metrics(), "train_time_s": train_time})

            # Feature importances → artefact CSV
            imp_df = (
                pd.Series(model.feature_importances_, index=feature_cols)
                .sort_values(ascending=False)
                .rename("importance")
                .to_frame()
            )
            imp_path = Path("data/gold/rf_feature_importances.csv")
            imp_path.parent.mkdir(parents=True, exist_ok=True)
            imp_df.to_csv(imp_path)
            mlflow.log_artifact(str(imp_path), artifact_path="feature_importances")

            # Cross-validation optionnelle
            if self._cv_folds >= 2:
                cv = StratifiedKFold(n_splits=self._cv_folds, shuffle=True, random_state=42)
                cv_f1 = cross_val_score(
                    RandomForestClassifier(**self._params), X, y,
                    cv=cv, scoring="f1_weighted", n_jobs=-1,
                )
                mlflow.log_metrics({
                    "cv_f1_mean": float(cv_f1.mean()),
                    "cv_f1_std": float(cv_f1.std()),
                })

            # Signature MLflow inférée depuis les données
            signature = infer_signature(X_train, model.predict(X_train))
            mlflow.sklearn.log_model(
                model,
                name=MODEL_NAME,
                registered_model_name=MODEL_NAME,
                signature=signature,
                input_example=X_train[:3],
            )

        logger.info("RandomForest entraîné en %.1fs — %s", train_time, result.summary())
        return result
