from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from cybersentinel.api.routes import health, model_info, prediction
from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:  # noqa: ARG001
    logger.info("CyberSentinel AI API démarrage...")
    # Pré-charge le modèle au démarrage
    from cybersentinel.api.services.model_predictor import get_predictor
    get_predictor()
    yield
    logger.info("CyberSentinel AI API arrêt")


app = FastAPI(
    title="CyberSentinel AI",
    description="API de détection de cyberattaques en temps réel (CICIDS2017)",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(prediction.router)
app.include_router(model_info.router)
