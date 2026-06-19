from fastapi import APIRouter

from cybersentinel.api.schemas.response_schema import HealthResponse
from cybersentinel.api.services.model_predictor import get_predictor

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["Monitoring"])
def health_check() -> HealthResponse:
    predictor = get_predictor()
    return HealthResponse(status="ok", model_loaded=predictor.is_ready)
