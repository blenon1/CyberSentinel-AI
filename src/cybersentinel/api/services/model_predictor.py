from __future__ import annotations

from functools import lru_cache
from typing import Any, Literal

import numpy as np

from cybersentinel.api.schemas.prediction_schema import NetworkFeatures
from cybersentinel.api.schemas.response_schema import PredictionResponse
from cybersentinel.core.config import get_settings
from cybersentinel.core.exceptions import ModelNotFoundError, PredictionError
from cybersentinel.core.logger import get_logger
from cybersentinel.ml.model_registry import ModelRegistry

logger = get_logger(__name__)

_RISK_THRESHOLDS = {"HIGH": 0.8, "MEDIUM": 0.5}

_RECOMMENDATIONS = {
    "HIGH": "Bloquer immédiatement l'IP source et alerter le SOC.",
    "MEDIUM": "Surveiller le flux et enregistrer pour analyse.",
    "LOW": "Trafic normal — aucune action requise.",
}


class ModelPredictor:
    """Charge le modèle Production depuis MLflow et expose la méthode predict()."""

    def __init__(self) -> None:
        self._registry = ModelRegistry()
        self._model: Any = None
        self._model_name: str = ""
        self._load_model()

    def _load_model(self) -> None:
        cfg = get_settings().mlflow
        try:
            self._model = self._registry.load_production_model(cfg.registered_model_name)
            productions = self._registry.list_production_models()
            self._model_name = productions[0]["name"] if productions else cfg.registered_model_name
            logger.info("Modèle de prédiction chargé : %s", self._model_name)
        except Exception as exc:
            # ModelNotFoundError ou erreur de connexion MLflow (serveur absent)
            logger.warning("Modèle non disponible au démarrage : %s", exc)

    @property
    def is_ready(self) -> bool:
        return self._model is not None

    def predict(self, features: NetworkFeatures) -> PredictionResponse:
        if not self.is_ready:
            raise PredictionError("Aucun modèle chargé en Production")

        feature_array = np.array([[
            features.flow_duration, features.total_fwd_packets,
            features.total_bwd_packets, features.total_length_fwd_packets,
            features.total_length_bwd_packets, features.fwd_packet_length_max,
            features.fwd_packet_length_min, features.fwd_packet_length_mean,
            features.bwd_packet_length_max, features.flow_bytes_per_s,
            features.flow_packets_per_s, features.flow_iat_mean,
            features.syn_flag_count, features.ack_flag_count,
            features.fin_flag_count, features.rst_flag_count,
        ]])

        try:
            import pandas as pd
            df_input = pd.DataFrame(feature_array)
            raw_pred = self._model.predict(df_input)
            is_attack = bool(raw_pred[0])

            proba = 0.5
            if hasattr(self._model, "predict_proba"):
                proba_raw = self._model.predict_proba(df_input)
                proba = float(proba_raw[0][1])

        except Exception as exc:
            raise PredictionError(f"Erreur inférence : {exc}") from exc

        label = "BENIGN" if not is_attack else "ATTACK"
        risk_level = self._compute_risk(is_attack, proba)

        return PredictionResponse(
            label=label,
            is_attack=is_attack,
            probability=round(proba, 4),
            risk_level=risk_level,
            recommendation=_RECOMMENDATIONS[risk_level],
            model_name=self._model_name,
        )

    @staticmethod
    def _compute_risk(is_attack: bool, proba: float) -> Literal["LOW", "MEDIUM", "HIGH"]:
        if not is_attack:
            return "LOW"
        if proba >= _RISK_THRESHOLDS["HIGH"]:
            return "HIGH"
        if proba >= _RISK_THRESHOLDS["MEDIUM"]:
            return "MEDIUM"
        return "LOW"


@lru_cache(maxsize=1)
def get_predictor() -> ModelPredictor:
    return ModelPredictor()
