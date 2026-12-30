"""Account profile, transaction history, and assessment history endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.dependencies import get_db_session, get_evaluation_service
from api.schemas.transaction import (
    AccountListResponse,
    AccountProfileResponse,
    AssessmentHistoryResponse,
    TransactionHistoryResponse,
)
from api.services.evaluation_service import TransactionEvaluationService

router = APIRouter(prefix="/api/v1/accounts", tags=["accounts"])


@router.get("", response_model=AccountListResponse)
def list_accounts(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db_session),
    service: TransactionEvaluationService = Depends(get_evaluation_service),
) -> AccountListResponse:
    return service.list_accounts(session=session, limit=limit, offset=offset)


@router.get("/{account_id}/profile", response_model=AccountProfileResponse)
def get_account_profile(
    account_id: str,
    as_of_step: int | None = Query(default=None, ge=0),
    session: Session = Depends(get_db_session),
    service: TransactionEvaluationService = Depends(get_evaluation_service),
) -> AccountProfileResponse:
    return service.get_account_profile(
        session=session, account_id=account_id, as_of_step=as_of_step
    )


@router.get("/{account_id}/assessments", response_model=AssessmentHistoryResponse)
def get_account_assessments(
    account_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db_session),
    service: TransactionEvaluationService = Depends(get_evaluation_service),
) -> AssessmentHistoryResponse:
    return service.get_account_assessments(
        session=session, account_id=account_id, limit=limit, offset=offset
    )


@router.get("/{account_id}/transactions", response_model=TransactionHistoryResponse)
def get_account_transactions(
    account_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db_session),
    service: TransactionEvaluationService = Depends(get_evaluation_service),
) -> TransactionHistoryResponse:
    return service.get_account_transactions(
        session=session, account_id=account_id, limit=limit, offset=offset
    )
