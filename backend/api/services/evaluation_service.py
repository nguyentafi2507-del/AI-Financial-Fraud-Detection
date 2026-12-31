"""Orchestration service for end-to-end transaction risk assessment."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from api.schemas.transaction import (
    AccountListResponse,
    AccountProfileResponse,
    AccountSummaryItem,
    AssessmentHistoryItem,
    AssessmentHistoryResponse,
    SignalItem,
    TransactionEvaluateRequest,
    TransactionEvaluateResponse,
    TransactionHistoryItem,
    TransactionHistoryResponse,
)
from database.repositories.account_repository import AccountRepository
from database.repositories.assessment_repository import AssessmentRepository
from src.behavioral.feature_extractor import BehavioralFeatureExtractor, TransactionRecord
from src.behavioral.profiler import AccountProfiler
from src.common.logging_config import get_logger
from src.detection.risk_engine import RiskAssessmentEngine
from src.detection.rule_engine import RuleEngine
from src.models.base import ModelArtifactError
from src.models.inference import HybridModelService
from src.recommendations.recommendation_engine import RecommendationEngine

logger = get_logger(__name__)


class AppError(Exception):
    """Structured domain/application exception translated cleanly into JSON responses."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class AccountNotFoundError(AppError):
    def __init__(self, account_id: str) -> None:
        super().__init__(
            status_code=404,
            code="ACCOUNT_NOT_FOUND",
            message=f"The requested account '{account_id}' does not exist.",
        )


class ModelNotReadyError(AppError):
    def __init__(self, message: str = "Required AI model artifacts are not loaded.") -> None:
        super().__init__(status_code=503, code="MODEL_NOT_READY", message=message)


class DatabaseOperationError(AppError):
    def __init__(self, message: str = "Database operation failed.") -> None:
        super().__init__(status_code=500, code="DATABASE_ERROR", message=message)


class TransactionEvaluationService:
    """Coordinates history retrieval, feature extraction, model inference, risk, and storage."""

    def __init__(
        self,
        model_service: HybridModelService,
        feature_extractor: BehavioralFeatureExtractor | None = None,
        account_profiler: AccountProfiler | None = None,
        rule_engine: RuleEngine | None = None,
        risk_engine: RiskAssessmentEngine | None = None,
        recommendation_engine: RecommendationEngine | None = None,
    ) -> None:
        self.model_service = model_service
        self.feature_extractor = feature_extractor or BehavioralFeatureExtractor()
        self.account_profiler = account_profiler or AccountProfiler()
        self.rule_engine = rule_engine or RuleEngine()
        self.risk_engine = risk_engine or RiskAssessmentEngine()
        self.recommendation_engine = recommendation_engine or RecommendationEngine()

    def evaluate_transaction(
        self,
        session: Session,
        request: TransactionEvaluateRequest,
    ) -> TransactionEvaluateResponse:
        """Execute full modular-monolith risk assessment pipeline for a single transaction."""
        if not self.model_service.is_ready:
            raise ModelNotReadyError(
                "Model artifacts are missing or failed to load. Train baseline models before evaluating."
            )

        acct_repo = AccountRepository(session)
        assess_repo = AssessmentRepository(session)

        try:
            account = acct_repo.get_account(request.account_id)
        except SQLAlchemyError as exc:
            logger.error("Database lookup failed", extra={"error": str(exc)})
            raise DatabaseOperationError("Unable to query account records.") from exc

        if account is None:
            raise AccountNotFoundError(request.account_id)

        try:
            history_df = acct_repo.get_prior_context_transactions_df(
                account_id=request.account_id,
                recipient_id=request.recipient_id,
                max_step=request.step,
                exclude_transaction_id=request.transaction_id,
            )
        except SQLAlchemyError as exc:
            logger.error("Failed loading account history", extra={"error": str(exc)})
            raise DatabaseOperationError("Unable to load account transaction history.") from exc

        target = TransactionRecord(
            transaction_id=request.transaction_id,
            account_id=request.account_id,
            recipient_id=request.recipient_id,
            step=request.step,
            transaction_type=request.transaction_type,
            amount=request.amount,
            old_balance_org=request.old_balance_org,
        )

        extracted = self.feature_extractor.extract_for_transaction(target, history_df)

        try:
            model_scores = self.model_service.predict_single(extracted)
        except ModelArtifactError as exc:
            raise ModelNotReadyError(str(exc)) from exc

        rule_result = self.rule_engine.evaluate(target, extracted)
        risk_output = self.risk_engine.assess(
            fraud_score=model_scores.fraud_score,
            anomaly_score=model_scores.anomaly_score,
            rule_score=rule_result.rule_score,
            insufficient_history=extracted.profile.insufficient_history,
        )
        rec_output = self.recommendation_engine.generate(
            assessment=risk_output,
            triggered_signals=rule_result.triggered_signals,
            fraud_threshold=model_scores.xgboost_threshold,
            anomaly_threshold=0.5,
        )

        # Persist transaction (if requested or needed for FK), profile snapshot, assessment, and reasons
        try:
            acct_repo.add_transaction(
                transaction_id=target.transaction_id,
                account_id=target.account_id,
                recipient_id=target.recipient_id,
                step=target.step,
                transaction_type=target.transaction_type,
                amount=target.amount,
                is_fraud_label=None,
            )
            acct_repo.save_profile_snapshot(extracted.profile)
            assessment_row = assess_repo.save_assessment(
                transaction_id=target.transaction_id,
                account_id=target.account_id,
                assessment_output=risk_output,
                triggered_signals=rule_result.triggered_signals,
                recommendations=rec_output.recommendations,
                limitations=rec_output.limitations,
                model_version=model_scores.model_version,
            )
            session.commit()
            session.refresh(assessment_row)
        except SQLAlchemyError as exc:
            session.rollback()
            logger.error("Database persistence failed", extra={"error": str(exc)})
            raise DatabaseOperationError(
                "Failed to persist risk assessment to the database."
            ) from exc

        signal_items = [
            SignalItem(
                rule_id=sig.rule_id,
                severity=sig.severity.value,
                description=sig.description,
                observed_value=sig.observed_value,
                baseline_value=sig.baseline_value,
            )
            for sig in rule_result.triggered_signals
        ]

        return TransactionEvaluateResponse(
            assessment_id=assessment_row.assessment_id,
            transaction_id=target.transaction_id,
            account_id=target.account_id,
            fraud_score=risk_output.fraud_score,
            anomaly_score=risk_output.anomaly_score,
            rule_score=risk_output.rule_score,
            risk_score=risk_output.risk_score,
            risk_level=risk_output.risk_level.value,
            insufficient_history=risk_output.insufficient_history,
            signals=signal_items,
            reasons=rec_output.reasons,
            recommendations=rec_output.recommendations,
            limitations=rec_output.limitations,
            model_version=model_scores.model_version,
            evaluated_at=assessment_row.created_at or datetime.now(timezone.utc),
        )

    def get_account_profile(
        self,
        session: Session,
        account_id: str,
        as_of_step: int | None = None,
    ) -> AccountProfileResponse:
        acct_repo = AccountRepository(session)
        try:
            account = acct_repo.get_account(account_id)
        except SQLAlchemyError as exc:
            raise DatabaseOperationError("Unable to query account records.") from exc

        if account is None:
            raise AccountNotFoundError(account_id)

        try:
            history_df = acct_repo.get_prior_transactions_df(
                account_id=account_id,
                max_step=as_of_step,
            )
        except SQLAlchemyError as exc:
            raise DatabaseOperationError("Unable to load account history.") from exc

        profile = self.account_profiler.build_profile(
            account_id=account_id,
            history_df=history_df,
            as_of_step=as_of_step,
        )
        return AccountProfileResponse(**profile.to_dict())

    def get_account_assessments(
        self,
        session: Session,
        account_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> AssessmentHistoryResponse:
        acct_repo = AccountRepository(session)
        assess_repo = AssessmentRepository(session)

        try:
            account = acct_repo.get_account(account_id)
        except SQLAlchemyError as exc:
            raise DatabaseOperationError("Unable to query account records.") from exc
        if account is None:
            raise AccountNotFoundError(account_id)

        try:
            rows, total = assess_repo.get_account_assessments(
                account_id=account_id, limit=limit, offset=offset
            )
        except SQLAlchemyError as exc:
            raise DatabaseOperationError("Unable to query assessment history.") from exc

        items = [
            AssessmentHistoryItem(
                assessment_id=row.assessment_id,
                transaction_id=row.transaction_id,
                account_id=row.account_id,
                fraud_score=row.fraud_score,
                anomaly_score=row.anomaly_score,
                rule_score=row.rule_score,
                risk_score=row.risk_score,
                risk_level=row.risk_level,
                insufficient_history=row.insufficient_history,
                model_version=row.model_version,
                signals=[
                    SignalItem(
                        rule_id=r.rule_id,
                        severity=r.severity,
                        description=r.description,
                    )
                    for r in row.reasons
                ],
                recommendations=list(row.recommendations_json or []),
                limitations=list(row.limitations_json or []),
                created_at=row.created_at,
            )
            for row in rows
        ]
        return AssessmentHistoryResponse(
            account_id=account_id,
            total=total,
            limit=limit,
            offset=offset,
            items=items,
        )

    def get_account_transactions(
        self,
        session: Session,
        account_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> TransactionHistoryResponse:
        acct_repo = AccountRepository(session)
        try:
            account = acct_repo.get_account(account_id)
        except SQLAlchemyError as exc:
            raise DatabaseOperationError("Unable to query account records.") from exc
        if account is None:
            raise AccountNotFoundError(account_id)

        try:
            rows, total = acct_repo.get_transactions_paginated(
                account_id=account_id, limit=limit, offset=offset
            )
        except SQLAlchemyError as exc:
            raise DatabaseOperationError("Unable to query transaction history.") from exc

        items = [
            TransactionHistoryItem(
                transaction_id=r.transaction_id,
                account_id=r.account_id,
                recipient_id=r.recipient_id,
                step=int(r.step),
                transaction_type=r.transaction_type,
                amount=float(r.amount),
                created_at=r.created_at,
            )
            for r in rows
        ]
        return TransactionHistoryResponse(
            account_id=account_id,
            total=total,
            limit=limit,
            offset=offset,
            items=items,
        )

    def list_accounts(
        self,
        session: Session,
        limit: int = 50,
        offset: int = 0,
    ) -> AccountListResponse:
        acct_repo = AccountRepository(session)
        try:
            rows, total = acct_repo.list_accounts(limit=limit, offset=offset)
        except SQLAlchemyError as exc:
            raise DatabaseOperationError("Unable to list accounts.") from exc

        return AccountListResponse(
            total=total,
            limit=limit,
            offset=offset,
            items=[
                AccountSummaryItem(account_id=r.account_id, created_at=r.created_at)
                for r in rows
            ],
        )
