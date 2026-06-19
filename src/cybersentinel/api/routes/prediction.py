from fastapi import APIRouter, HTTPException

from cybersentinel.api.schemas.prediction_schema import NetworkFeatures
from cybersentinel.api.schemas.response_schema import PredictionResponse
from cybersentinel.api.services.model_predictor import get_predictor
from cybersentinel.core.exceptions import ModelNotFoundError, PredictionError

router = APIRouter()


@router.post("/predict", response_model=PredictionResponse, tags=["Prediction"])
def predict(features: NetworkFeatures) -> PredictionResponse:
    """
    Analyse un flux réseau et retourne le label prédit, la probabilité,
    le niveau de risque et une recommandation.
    """
    predictor = get_predictor()
    try:
        return predictor.predict(features)
    except ModelNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except PredictionError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
