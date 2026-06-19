from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class PredictionResponse(BaseModel):
    label: str = Field(..., description="Label prédit (BENIGN ou type d'attaque)")
    is_attack: bool
    probability: float = Field(..., ge=0, le=1, description="Probabilité d'attaque")
    risk_level: Literal["LOW", "MEDIUM", "HIGH"]
    recommendation: str
    model_name: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"] = "ok"
    version: str = "0.1.0"
    model_loaded: bool = False


class ModelInfoResponse(BaseModel):
    model_name: str
    version: str
    stage: str
    run_id: str
    metrics: dict[str, float]


class ErrorResponse(BaseModel):
    error: str
    detail: str | None = None
