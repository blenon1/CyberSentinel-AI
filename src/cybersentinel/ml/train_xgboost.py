from __future__ import annotations

import time
from pathlib import Path

import mlflow
import mlflow.xgboost
import numpy as np
import pandas as pd
from mlflow.models import infer_signature
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from xgboost import XGBClassifier

from cybersentinel.core.config import get_settings
from cybersentinel.core.logger import get_logger
from cybersentinel.ml.evaluate import EvaluationResult, ModelEvaluator

logger = get_logger(__name__)

MODEL_NAME = "xgboost"
EXCLUDE_COLS = frozenset(("label", "label_encoded", "is_attack", "timestamp"))


class XGBoostTrainer:
    """Entraîne un XGBoost avec tracking MLflow.

    Gère le déséquilibre de classes via scale_pos_weight calculé sur les données.
    Early stopping sur le jeu de validation.
    """

    def __init__(
        self,
        n_estimators: int = 300,
        max_depth: int = 6,
        learning_rate: float = 0.05,
        subsample: float = 0.8,
        colsample_bytree: float = 0.8,
        early_stopping_rounds: int = 20,
        random_state: int = 42,
        test_size: float = 0.2,
        cv_folds: int = 0,
    ) -> None:
        self._params = {
            "n_estimators": n_estimators,
            "max_depth": max_depth,
            "learning_rate": learning_rate,
            "subsample": subsample,
            "colsample_bytree": colsample_bytree,
            "eval_metric": "logloss",
            "random_state": random_state,
            "n_jobs": -1,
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

        n_attack = int(y.sum())
        n_benign = len(y) - n_attack
        # scale_pos_weight = ratio bénin/attaque pour corriger le déséquilibre
        scale_pos_weight = n_benign / max(n_attack, 1)

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=self._test_size, random_state=42, stratify=y
        )

        params = {**self._params, "scale_pos_weight": round(scale_pos_weight, 2)}

        with mlflow.start_run(run_name=MODEL_NAME):
            mlflow.log_params({**params, "early_stopping_rounds": self._early_stopping_rounds})
            mlflow.set_tags({
                "dataset": "CICIDS2017",
                "model_type": MODEL_NAME,
                "n_samples": len(y),
                "n_features": len(feature_cols),
                "scale_pos_weight": f"{scale_pos_weight:.2f}",
            })

            t0 = time.perf_counter()
            model = XGBClassifier(**params, early_stopping_rounds=self._early_stopping_rounds)
            model.fit(
                X_train, y_train,
                eval_set=[(X_test, y_test)],
                verbose=False,
            )
            train_time = time.perf_counter() - t0

            best_iter = getattr(model, "best_iteration", params["n_estimators"])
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
            imp_path = Path("data/gold/xgb_feature_importances.csv")
            imp_path.parent.mkdir(parents=True, exist_ok=True)
            imp_df.to_csv(imp_path)
            mlflow.log_artifact(str(imp_path), artifact_path="feature_importances")

            # Cross-validation optionnelle
            if self._cv_folds >= 2:
                cv = StratifiedKFold(n_splits=self._cv_folds, shuffle=True, random_state=42)
                cv_f1 = cross_val_score(
                    XGBClassifier(**params, early_stopping_rounds=None, n_estimators=best_iter),
                    X, y, cv=cv, scoring="f1_weighted", n_jobs=-1,
                )
                mlflow.log_metrics({
                    "cv_f1_mean": float(cv_f1.mean()),
                    "cv_f1_std": float(cv_f1.std()),
                })

            signature = infer_signature(X_train, model.predict(X_train))
            mlflow.xgboost.log_model(
                model,
                name=MODEL_NAME,
                registered_model_name=MODEL_NAME,
                signature=signature,
                input_example=X_train[:3],
            )

        logger.info("XGBoost entraîné en %.1fs (best_iter=%d) — %s", train_time, best_iter, result.summary())
        return result
