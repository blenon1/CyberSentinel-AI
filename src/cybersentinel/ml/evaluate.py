from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)


@dataclass
class EvaluationResult:
    model_name: str
    accuracy: float
    precision: float
    recall: float
    f1: float
    roc_auc: float
    confusion_matrix: list[list[int]]
    classification_report: str

    def to_dict(self) -> dict[str, float | str]:
        return {
            "model_name": self.model_name,
            "accuracy": self.accuracy,
            "precision": self.precision,
            "recall": self.recall,
            "f1": self.f1,
            "roc_auc": self.roc_auc,
        }

    def numeric_metrics(self) -> dict[str, float]:
        return {
            "accuracy": self.accuracy,
            "precision": self.precision,
            "recall": self.recall,
            "f1": self.f1,
            "roc_auc": self.roc_auc,
        }

    def summary(self) -> str:
        return (
            f"{self.model_name} | acc={self.accuracy:.4f} prec={self.precision:.4f} "
            f"rec={self.recall:.4f} f1={self.f1:.4f} auc={self.roc_auc:.4f}"
        )


class ModelEvaluator:
    """Évalue un modèle sklearn sur un jeu de test et retourne les métriques RNCP."""

    @staticmethod
    def evaluate(
        model_name: str,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        y_proba: np.ndarray | None = None,
    ) -> EvaluationResult:
        acc = accuracy_score(y_true, y_pred)
        prec = precision_score(y_true, y_pred, average="weighted", zero_division=0)
        rec = recall_score(y_true, y_pred, average="weighted", zero_division=0)
        f1 = f1_score(y_true, y_pred, average="weighted", zero_division=0)

        auc = 0.0
        if y_proba is not None:
            try:
                if y_proba.ndim == 2 and y_proba.shape[1] == 2:
                    auc = roc_auc_score(y_true, y_proba[:, 1])
                else:
                    auc = roc_auc_score(y_true, y_proba, multi_class="ovr", average="weighted")
            except ValueError:
                auc = 0.0

        cm = confusion_matrix(y_true, y_pred).tolist()
        report = classification_report(y_true, y_pred, zero_division=0)

        result = EvaluationResult(
            model_name=model_name,
            accuracy=acc,
            precision=prec,
            recall=rec,
            f1=f1,
            roc_auc=auc,
            confusion_matrix=cm,
            classification_report=report,
        )
        logger.info("%s", result.summary())
        return result

    @staticmethod
    def compare(results: list[EvaluationResult]) -> EvaluationResult:
        """Retourne le meilleur modèle selon le F1-score."""
        best = max(results, key=lambda r: r.f1)
        logger.info("Meilleur modèle : %s (F1=%.4f)", best.model_name, best.f1)
        return best

    @staticmethod
    def to_dataframe(results: list[EvaluationResult]) -> pd.DataFrame:
        return pd.DataFrame([r.to_dict() for r in results]).sort_values("f1", ascending=False)
