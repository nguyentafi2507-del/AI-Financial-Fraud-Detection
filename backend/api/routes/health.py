"""Health check endpoint reporting real DB and model readiness without secrets."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from api.dependencies import get_db_manager, get_model_service
from api.schemas.transaction import HealthResponse
from database.connection import DatabaseManager
from src.models.inference import HybridModelService

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    db_manager: DatabaseManager = Depends(get_db_manager),
    model_service: HybridModelService = Depends(get_model_service),
) -> HealthResponse:
    db_ok = db_manager.ping()
    models_status = model_service.status_dict()
    overall = "ok" if (db_ok and model_service.is_ready) else "degraded"
    return HealthResponse(
        status=overall,
        database="connected" if db_ok else "unavailable",
        models=models_status,
    )
