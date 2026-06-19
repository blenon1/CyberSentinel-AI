from fastapi import APIRouter, HTTPException

from cybersentinel.api.schemas.response_schema import ModelInfoResponse
from cybersentinel.ml.model_registry import ModelRegistry

router = APIRouter()


@router.get("/model-info", response_model=list[ModelInfoResponse], tags=["Model"])
def get_model_info() -> list[ModelInfoResponse]:
    registry = ModelRegistry()
    productions = registry.list_production_models()
    if not productions:
        raise HTTPException(status_code=404, detail="Aucun modèle en Production")

    results = []
    for prod in productions:
        metrics = registry.get_run_metrics(prod["run_id"])
        results.append(ModelInfoResponse(
            model_name=prod["name"],
            version=prod["version"],
            stage=prod["stage"],
            run_id=prod["run_id"],
            metrics=metrics,
        ))
    return results
