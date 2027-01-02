"""REST API endpoints for internal bank analyst Alert Triage Queue & Decisions."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.dependencies import get_db_session, get_evaluation_service
from api.routes.auth import get_optional_analyst
from api.schemas.alert import (
    AlertDetailResponse,
    AlertListResponse,
    CreateAlertDecisionRequest,
)
from api.services.evaluation_service import TransactionEvaluationService

router = APIRouter(prefix="/api/v1/alerts", tags=["alerts"])


@router.get("", response_model=AlertListResponse)
def list_alerts(
    status: str | None = Query(default=None, description="OPEN | IN_REVIEW | CLOSED | ALL"),
    risk_level: str | None = Query(default=None, description="HIGH_RISK | UNUSUAL | ALL"),
    sort_by: str = Query(default="risk_score", pattern="^(risk_score|amount|created_at)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db_session),
    service: TransactionEvaluationService = Depends(get_evaluation_service),
) -> AlertListResponse:
    """List flagged alerts for analyst triage with KPI counts, filtering, and sorting."""
    return service.list_alerts(
        session=session,
        status=status,
        risk_level=risk_level,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )


@router.get("/{alert_id}", response_model=AlertDetailResponse)
def get_alert_detail(
    alert_id: str,
    session: Session = Depends(get_db_session),
    service: TransactionEvaluationService = Depends(get_evaluation_service),
) -> AlertDetailResponse:
    """Fetch complete alert dossier: 3 scores, SHAP bars, signals, 2-sided history & decisions."""
    return service.get_alert_detail(session=session, alert_id=alert_id)


@router.post("/{alert_id}/decisions", response_model=AlertDetailResponse)
def submit_alert_decision(
    alert_id: str,
    payload: CreateAlertDecisionRequest,
    session: Session = Depends(get_db_session),
    service: TransactionEvaluationService = Depends(get_evaluation_service),
    analyst: dict[str, Any] | None = Depends(get_optional_analyst),
) -> AlertDetailResponse:
    """Append an analyst decision (SUSPICIOUS / FALSE_ALARM / NEEDS_REVIEW) with version lock."""
    actor = None
    if analyst is not None:
        display = str(analyst.get("display_name") or "").strip()
        uname = str(analyst.get("username") or "").strip()
        actor = f"{display} ({uname})" if display and uname else (display or uname or None)
    return service.submit_alert_decision(
        session=session,
        alert_id=alert_id,
        request=payload,
        actor_name=actor,
    )
