"""FastAPI application entrypoint with lifespan model loading and structured error handling."""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routes import (
    accounts_router,
    alerts_router,
    auth_router,
    health_router,
    transactions_router,
)
from api.services.evaluation_service import AppError, TransactionEvaluationService
from database.connection import DatabaseManager
from src.behavioral.feature_extractor import BehavioralFeatureExtractor
from src.behavioral.profiler import AccountProfiler
from src.behavioral.schema import get_default_feature_schema
from src.common.config import Settings, get_settings
from src.common.logging_config import configure_logging, get_logger
from src.detection.risk_engine import RiskAssessmentEngine
from src.detection.rule_engine import RuleEngine
from src.models.inference import HybridModelService
from src.recommendations.recommendation_engine import RecommendationEngine

logger = get_logger(__name__)


def create_app(
    settings: Settings | None = None,
    db_manager: DatabaseManager | None = None,
    model_service: HybridModelService | None = None,
) -> FastAPI:
    """Create and configure the FastAPI modular-monolith application."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        active_db = db_manager or DatabaseManager(cfg.database_url)
        try:
            active_db.init_db()
        except Exception as exc:
            logger.error("Database initialization failed during startup", extra={"error": str(exc)})

        active_models = model_service or HybridModelService(
            ml_artifact_dir=cfg.ml_artifact_dir,
            dl_artifact_dir=cfg.dl_artifact_dir,
        )
        if not active_models.is_ready:
            active_models.load_all(raise_on_missing=False)

        active_schema = (
            active_models.xgb_predictor.schema
            if active_models.xgb_predictor.is_loaded and active_models.xgb_predictor.schema
            else get_default_feature_schema(sequence_length=cfg.sequence_length)
        )
        risk_engine = RiskAssessmentEngine.load_from_dir(cfg.model_artifact_dir)

        application.state.settings = cfg
        application.state.db_manager = active_db
        application.state.model_service = active_models
        application.state.evaluation_service = TransactionEvaluationService(
            model_service=active_models,
            feature_extractor=BehavioralFeatureExtractor(schema=active_schema),
            account_profiler=AccountProfiler(),
            rule_engine=RuleEngine(),
            risk_engine=risk_engine,
            recommendation_engine=RecommendationEngine(),
        )
        logger.info(
            "API startup complete",
            extra={"models": active_models.status_dict(), "env": cfg.app_env},
        )
        yield
        if db_manager is None:
            active_db.dispose()

    app = FastAPI(
        title="AI Financial Fraud Detection & Behavioral Anomaly API",
        version="0.1.0",
        description=(
            "Decision-support API combining XGBoost, GRU Autoencoder, and interpretable "
            "behavioral rules on synthetic PaySim-compatible transaction histories."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_guard_and_logging(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length and content_length.isdigit():
            if int(content_length) > cfg.max_payload_bytes:
                return JSONResponse(
                    status_code=413,
                    content={
                        "detail": {
                            "code": "PAYLOAD_TOO_LARGE",
                            "message": f"Payload exceeds {cfg.max_payload_bytes} bytes limit.",
                        }
                    },
                )

        req_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        start = time.perf_counter()
        response = await call_next(request)
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        response.headers["x-request-id"] = req_id
        logger.info(
            "HTTP request completed",
            extra={
                "request_id": req_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "latency_ms": latency_ms,
            },
        )
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": {"code": exc.code, "message": exc.message}},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        code = "VALIDATION_ERROR"
        for err in errors:
            msg = str(err.get("msg", ""))
            loc = [str(part) for part in err.get("loc", [])]
            if "INVALID_TRANSACTION_TYPE" in msg:
                code = "INVALID_TRANSACTION_TYPE"
                break
            if "amount" in loc:
                code = "INVALID_AMOUNT"
                break

        first_msg = errors[0].get("msg", "Request validation failed.") if errors else "Invalid request."
        safe_errors = [
            {
                "loc": [str(part) for part in err.get("loc", [])],
                "msg": str(err.get("msg", "")),
                "type": str(err.get("type", "")),
            }
            for err in errors
        ]
        return JSONResponse(
            status_code=422,
            content={
                "detail": {
                    "code": code,
                    "message": str(first_msg),
                    "errors": safe_errors,
                }
            },
        )

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(alerts_router)
    app.include_router(transactions_router)
    app.include_router(accounts_router)
    return app


app = create_app()
