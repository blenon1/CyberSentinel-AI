"""Tests unitaires — API FastAPI /health et /predict."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from cybersentinel.api.schemas.prediction_schema import NetworkFeatures
from cybersentinel.api.schemas.response_schema import PredictionResponse

VALID_FEATURES = {
    "flow_duration": 12345.0,
    "total_fwd_packets": 10,
    "total_bwd_packets": 8,
    "total_length_fwd_packets": 1500.0,
    "total_length_bwd_packets": 900.0,
    "fwd_packet_length_max": 200.0,
    "fwd_packet_length_min": 40.0,
    "fwd_packet_length_mean": 150.0,
    "bwd_packet_length_max": 180.0,
    "flow_bytes_per_s": 12000.0,
    "flow_packets_per_s": 50.0,
    "flow_iat_mean": 250.0,
    "syn_flag_count": 1,
    "ack_flag_count": 8,
    "fin_flag_count": 1,
    "rst_flag_count": 0,
}

_MOCK_RESPONSE = PredictionResponse(
    label="BENIGN",
    is_attack=False,
    probability=0.05,
    risk_level="LOW",
    recommendation="Trafic normal — aucune action requise.",
    model_name="random_forest",
)


@pytest.fixture(autouse=True)
def mock_predictor_globally():
    """Patch get_predictor au niveau app pour éviter toute connexion MLflow."""
    mock = MagicMock()
    mock.is_ready = True
    mock.predict.return_value = _MOCK_RESPONSE
    # Patch partout où get_predictor est utilisé
    with patch("cybersentinel.api.services.model_predictor.get_predictor", return_value=mock), \
         patch("cybersentinel.api.routes.health.get_predictor", return_value=mock), \
         patch("cybersentinel.api.routes.prediction.get_predictor", return_value=mock):
        # Vider le cache lru_cache entre les tests
        from cybersentinel.api.services.model_predictor import get_predictor
        get_predictor.cache_clear()
        yield mock


@pytest.fixture
def client():
    from cybersentinel.api.app import app
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


class TestHealthEndpoint:
    def test_health_returns_200(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_health_response_schema(self, client):
        data = client.get("/health").json()
        assert "status" in data
        assert "model_loaded" in data


class TestPredictEndpoint:
    def test_predict_valid_input(self, client):
        resp = client.post("/predict", json=VALID_FEATURES)
        assert resp.status_code == 200
        data = resp.json()
        assert "label" in data
        assert "probability" in data
        assert "risk_level" in data
        assert "recommendation" in data

    def test_predict_missing_field_returns_422(self, client):
        incomplete = {k: v for k, v in VALID_FEATURES.items() if k != "flow_duration"}
        resp = client.post("/predict", json=incomplete)
        assert resp.status_code == 422

    def test_predict_negative_value_returns_422(self, client):
        bad = {**VALID_FEATURES, "flow_duration": -1.0}
        resp = client.post("/predict", json=bad)
        assert resp.status_code == 422

    def test_predict_benign_risk_low(self, client):
        data = client.post("/predict", json=VALID_FEATURES).json()
        assert data["risk_level"] == "LOW"
        assert not data["is_attack"]


class TestNetworkFeaturesSchema:
    def test_valid_features_parsed(self):
        f = NetworkFeatures(**VALID_FEATURES)
        assert f.flow_duration == 12345.0

    def test_negative_flow_duration_raises(self):
        with pytest.raises(Exception):
            NetworkFeatures(**{**VALID_FEATURES, "flow_duration": -1.0})
