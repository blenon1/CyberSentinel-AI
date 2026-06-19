"""Tests unitaires — entraînement ML et évaluation (avec données synthétiques)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cybersentinel.ml.evaluate import EvaluationResult, ModelEvaluator


def _make_mart(n: int = 200, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "flow_duration": rng.uniform(0, 1_000_000, n),
        "total_fwd_packets": rng.uniform(1, 100, n),
        "total_bwd_packets": rng.uniform(1, 50, n),
        "total_length_fwd_packets": rng.uniform(0, 10000, n),
        "total_length_bwd_packets": rng.uniform(0, 8000, n),
        "fwd_packet_length_max": rng.uniform(0, 1500, n),
        "fwd_packet_length_min": rng.uniform(0, 100, n),
        "fwd_packet_length_mean": rng.uniform(0, 1000, n),
        "bwd_packet_length_max": rng.uniform(0, 1500, n),
        "flow_bytes_per_s": rng.uniform(0, 1_000_000, n),
        "flow_packets_per_s": rng.uniform(0, 10_000, n),
        "flow_iat_mean": rng.uniform(0, 100_000, n),
        "syn_flag_count": rng.uniform(0, 10, n),
        "ack_flag_count": rng.uniform(0, 100, n),
        "fin_flag_count": rng.uniform(0, 5, n),
        "rst_flag_count": rng.uniform(0, 3, n),
        "packet_ratio": rng.uniform(0, 1, n),
        "bytes_per_packet": rng.uniform(0, 1000, n),
        "syn_ack_ratio": rng.uniform(0, 1, n),
        "label": rng.choice(["BENIGN", "DoS Hulk"], n),
        "label_encoded": rng.integers(0, 2, n),
        "is_attack": rng.integers(0, 2, n),
    })


class TestModelEvaluator:
    def setup_method(self):
        rng = np.random.default_rng(0)
        self.y_true = rng.integers(0, 2, 100)
        self.y_pred = rng.integers(0, 2, 100)
        self.y_proba = rng.uniform(0, 1, (100, 2))
        self.y_proba /= self.y_proba.sum(axis=1, keepdims=True)

    def test_evaluate_returns_result(self):
        result = ModelEvaluator.evaluate("test_model", self.y_true, self.y_pred, self.y_proba)
        assert isinstance(result, EvaluationResult)
        assert result.model_name == "test_model"

    def test_metrics_in_range(self):
        result = ModelEvaluator.evaluate("test_model", self.y_true, self.y_pred, self.y_proba)
        assert 0.0 <= result.accuracy <= 1.0
        assert 0.0 <= result.precision <= 1.0
        assert 0.0 <= result.recall <= 1.0
        assert 0.0 <= result.f1 <= 1.0
        assert 0.0 <= result.roc_auc <= 1.0

    def test_confusion_matrix_shape(self):
        result = ModelEvaluator.evaluate("test_model", self.y_true, self.y_pred)
        assert len(result.confusion_matrix) == 2
        assert len(result.confusion_matrix[0]) == 2

    def test_compare_picks_best_f1(self):
        r1 = EvaluationResult("m1", 0.8, 0.8, 0.8, 0.8, 0.9, [], "")
        r2 = EvaluationResult("m2", 0.9, 0.9, 0.9, 0.95, 0.95, [], "")
        best = ModelEvaluator.compare([r1, r2])
        assert best.model_name == "m2"

    def test_to_dataframe(self):
        r1 = EvaluationResult("m1", 0.8, 0.8, 0.8, 0.8, 0.9, [], "")
        r2 = EvaluationResult("m2", 0.9, 0.9, 0.9, 0.95, 0.95, [], "")
        df = ModelEvaluator.to_dataframe([r1, r2])
        assert len(df) == 2
        assert df.iloc[0]["model_name"] == "m2"


class TestRandomForestTrainer:
    def test_train_on_synthetic_data(self, tmp_path):
        df = _make_mart(200)
        mart_path = tmp_path / "mart_ml.parquet"
        df.to_parquet(mart_path)

        with pytest.MonkeyPatch.context() as mp:
            import mlflow
            import mlflow.sklearn  # noqa: F401
            mp.setattr(mlflow, "set_tracking_uri", lambda *_: None)
            mp.setattr(mlflow, "set_experiment", lambda *_: None)
            mp.setattr(mlflow, "start_run", lambda *_, **__: _FakeRun())
            mp.setattr(mlflow, "log_params", lambda *_: None)
            mp.setattr(mlflow, "log_metrics", lambda *_: None)
            mp.setattr(mlflow, "set_tag", lambda *_: None)
            mp.setattr(mlflow.sklearn, "log_model", lambda *_, **__: None)  # type: ignore[attr-defined]

            from cybersentinel.ml.train_random_forest import RandomForestTrainer
            result = RandomForestTrainer(n_estimators=10).train(str(mart_path))

        assert isinstance(result, EvaluationResult)
        assert result.accuracy > 0


class _FakeRun:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass
