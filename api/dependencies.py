"""FastAPI dependency injection providers for DB sessions and application services."""

from __future__ import annotations

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy.orm import Session

from api.services.evaluation_service import TransactionEvaluationService
from database.connection import DatabaseManager
from src.models.inference import HybridModelService


def get_db_manager(request: Request) -> DatabaseManager:
    return request.app.state.db_manager


def get_db_session(request: Request) -> Iterator[Session]:
    db_manager: DatabaseManager = request.app.state.db_manager
    yield from db_manager.get_session()


def get_model_service(request: Request) -> HybridModelService:
    return request.app.state.model_service


def get_evaluation_service(request: Request) -> TransactionEvaluationService:
    return request.app.state.evaluation_service
