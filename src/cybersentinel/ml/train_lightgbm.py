from __future__ import annotations

import time
from pathlib import Path

import mlflow
import mlflow.lightgbm  # noqa: F401
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, early_stopping, log_evaluation
from mlflow.models import infer_signature
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

from cybersentinel.core.config import get_settings
from cybersentinel.core.logger import get_logger
from cybersentinel.ml.evaluate import EvaluationResult, ModelEvaluator

logger = get_logger(__name__)

MODEL_NAME = "lightgbm"
EXCLUDE_COLS = frozenset(("label", "label_encoded", "is_attack", "timestamp"))


class LightGBMTrainer:
    """Entraîne un LightGBM avec tracking MLflow.

    Gère le déséquilibre via is_unbalance=True.
    Early stopping via callback LightGBM.
    """

    def __init__(
        self,
        n_estimators: int = 500,
        max_depth: int = -1,
        learning_rate: float = 0.05,
        num_leaves: int = 63,
        min_child_samples: int = 20,
        early_stopping_rounds: int = 30,
        random_state: int = 42,
        test_size: float = 0.2,
        cv_folds: int = 0,
    ) -> None:
        self._params = {
            "n_estimators": n_estimators,
            "max_depth": max_depth,
            "learning_rate": learning_rate,
            "num_leaves": num_leaves,
            "min_child_samples": min_child_samples,
            "is_unbalance": True,
            "random_state": random_state,
            "n_jobs": -1,
            "verbose": -1,
        }
        self._early_stopping_rounds = early_stopping_rounds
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

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=self._test_size, random_state=42, stratify=y
        )

        with mlflow.start_run(run_name=MODEL_NAME):
            mlflow.log_params({**self._params, "early_stopping_rounds": self._early_stopping_rounds})
            mlflow.set_tags({
                "dataset": "CICIDS2017",
                "model_type": MODEL_NAME,
                "n_samples": len(y),
                "n_features": len(feature_cols),
            })

            callbacks = [
                early_stopping(stopping_rounds=self._early_stopping_rounds, verbose=False),
                log_evaluation(period=-1),
            ]

            t0 = time.perf_counter()
            model = LGBMClassifier(**self._params)
            model.fit(
                X_train, y_train,
                eval_set=[(X_test, y_test)],
                callbacks=callbacks,
            )
            train_time = time.perf_counter() - t0

            best_iter = int(model.best_iteration_) if model.best_iteration_ else self._params["n_estimators"]
            mlflow.log_metric("best_iteration", best_iter)

            y_pred: np.ndarray = np.array(model.predict(X_test))
            y_proba: np.ndarray = np.array(model.predict_proba(X_test))

            result = ModelEvaluator.evaluate(MODEL_NAME, y_test, y_pred, y_proba)
            mlflow.log_metrics({**result.numeric_metrics(), "train_time_s": train_time})

            # Feature importances → artefact CSV
            imp_df = (
                pd.Series(model.feature_importances_, index=feature_cols)
                .sort_values(ascending=False)
                .rename("importance")
                .to_frame()
            )
            imp_path = Path("data/gold/lgbm_feature_importances.csv")
            imp_path.parent.mkdir(parents=True, exist_ok=True)
            imp_df.to_csv(imp_path)
            mlflow.log_artifact(str(imp_path), artifact_path="feature_importances")

            # Cross-validation optionnelle (sans early stopping pour la CV)
            if self._cv_folds >= 2:
                cv_params = {**self._params, "n_estimators": best_iter}
                cv = StratifiedKFold(n_splits=self._cv_folds, shuffle=True, random_state=42)
                cv_f1 = cross_val_score(
                    LGBMClassifier(**cv_params),  # type: ignore[arg-type]
                    X, y, cv=cv, scoring="f1_weighted", n_jobs=-1,
                )
                mlflow.log_metrics({
                    "cv_f1_mean": float(cv_f1.mean()),
                    "cv_f1_std": float(cv_f1.std()),
                })

            signature = infer_signature(X_train, model.predict(X_train))
            mlflow.lightgbm.log_model(  # type: ignore[attr-defined]
                model,
                name=MODEL_NAME,
                registered_model_name=MODEL_NAME,
                signature=signature,
                input_example=X_train[:3],
            )

        logger.info("LightGBM entraîné en %.1fs (best_iter=%d) — %s", train_time, best_iter, result.summary())
        return result
