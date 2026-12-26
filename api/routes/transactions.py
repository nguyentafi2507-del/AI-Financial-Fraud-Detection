"""Transaction risk evaluation endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.dependencies import get_db_session, get_evaluation_service
from api.schemas.transaction import TransactionEvaluateRequest, TransactionEvaluateResponse
from api.services.evaluation_service import TransactionEvaluationService

router = APIRouter(prefix="/api/v1/transactions", tags=["transactions"])


@router.post("/evaluate", response_model=TransactionEvaluateResponse)
def evaluate_transaction(
    payload: TransactionEvaluateRequest,
    session: Session = Depends(get_db_session),
    service: TransactionEvaluationService = Depends(get_evaluation_service),
) -> TransactionEvaluateResponse:
    return service.evaluate_transaction(session=session, request=payload)
