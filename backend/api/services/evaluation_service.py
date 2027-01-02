"""Orchestration service for transaction risk assessment, idempotency, SHAP, and alert triage."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from api.schemas.alert import (
    AlertDecisionItem,
    AlertDetailResponse,
    AlertListItem,
    AlertListResponse,
    AlertSummaryStats,
    CreateAlertDecisionRequest,
)
from api.schemas.transaction import (
    AccountListResponse,
    AccountProfileResponse,
    AccountSummaryItem,
    AssessmentHistoryItem,
    AssessmentHistoryResponse,
    FeatureContributionItem,
    SignalItem,
    TransactionEvaluateRequest,
    TransactionEvaluateResponse,
    TransactionHistoryItem,
    TransactionHistoryResponse,
)
from database.models import Alert, Transaction
from database.repositories.account_repository import AccountRepository
from database.repositories.alert_repository import (
    AlertRepository,
    AlertVersionConflictError,
)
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


class AlertNotFoundError(AppError):
    def __init__(self, alert_id: str) -> None:
        super().__init__(
            status_code=404,
            code="ALERT_NOT_FOUND",
            message=f"Không tìm thấy hồ sơ cảnh báo '{alert_id}'.",
        )


class ModelNotReadyError(AppError):
    def __init__(self, message: str = "Required AI model artifacts are not loaded.") -> None:
        super().__init__(status_code=503, code="MODEL_NOT_READY", message=message)


class DatabaseOperationError(AppError):
    def __init__(self, message: str = "Database operation failed.") -> None:
        super().__init__(status_code=500, code="DATABASE_ERROR", message=message)


def _same_transaction_payload(existing: Transaction, req: TransactionEvaluateRequest) -> bool:
    """Compare incoming payload against an already-persisted Transaction for idempotency."""
    existing_bal = (
        round(float(existing.old_balance_org), 2)
        if existing.old_balance_org is not None
        else None
    )
    req_bal = (
        round(float(req.old_balance_org), 2)
        if req.old_balance_org is not None
        else None
    )
    return (
        str(existing.account_id) == str(req.account_id)
        and str(existing.recipient_id) == str(req.recipient_id)
        and int(existing.step) == int(req.step)
        and str(existing.transaction_type).upper() == str(req.transaction_type).upper()
        and round(float(existing.amount), 2) == round(float(req.amount), 2)
        and existing_bal == req_bal
    )


def _txn_to_history_item(txn: Transaction) -> TransactionHistoryItem:
    return TransactionHistoryItem(
        transaction_id=txn.transaction_id,
        account_id=txn.account_id,
        recipient_id=txn.recipient_id,
        step=int(txn.step),
        transaction_type=txn.transaction_type,
        amount=float(txn.amount),
        old_balance_org=(
            float(txn.old_balance_org) if txn.old_balance_org is not None else None
        ),
        created_at=txn.created_at,
    )


class TransactionEvaluationService:
    """Coordinates history retrieval, feature extraction, model inference, SHAP, risk, and alerts."""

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
        """Execute full modular-monolith risk assessment with idempotency, SHAP & auto-alert."""
        if not self.model_service.is_ready:
            raise ModelNotReadyError(
                "Model artifacts are missing or failed to load. Train baseline models before evaluating."
            )

        acct_repo = AccountRepository(session)
        assess_repo = AssessmentRepository(session)
        alert_repo = AlertRepository(session)

        try:
            account = acct_repo.get_account(request.account_id)
        except SQLAlchemyError as exc:
            logger.error("Database lookup failed", extra={"error": str(exc)})
            raise DatabaseOperationError("Unable to query account records.") from exc

        if account is None:
            raise AccountNotFoundError(request.account_id)

        # Idempotency check on transaction_id
        try:
            existing_txn = acct_repo.get_transaction(request.transaction_id)
        except SQLAlchemyError as exc:
            raise DatabaseOperationError("Unable to check transaction idempotency.") from exc

        if existing_txn is not None:
            if not _same_transaction_payload(existing_txn, request):
                raise AppError(
                    status_code=409,
                    code="DUPLICATE_TRANSACTION_CONFLICT",
                    message=(
                        f"Mã giao dịch '{request.transaction_id}' đã tồn tại với nội dung khác. "
                        "Vui lòng sử dụng mã giao dịch mới."
                    ),
                )
            existing_assessment = assess_repo.get_by_transaction_id(request.transaction_id)
            if existing_assessment is not None:
                cached_signals = [
                    SignalItem(
                        rule_id=r.rule_id,
                        severity=r.severity,
                        description=r.description,
                    )
                    for r in existing_assessment.reasons
                ]
                cached_contribs = [
                    FeatureContributionItem(**item)
                    for item in (existing_assessment.shap_contributions_json or [])
                ]
                return TransactionEvaluateResponse(
                    assessment_id=existing_assessment.assessment_id,
                    transaction_id=existing_assessment.transaction_id,
                    account_id=existing_assessment.account_id,
                    alert_id=(
                        existing_assessment.alert.alert_id
                        if existing_assessment.alert is not None
                        else None
                    ),
                    fraud_score=existing_assessment.fraud_score,
                    anomaly_score=existing_assessment.anomaly_score,
                    rule_score=existing_assessment.rule_score,
                    risk_score=existing_assessment.risk_score,
                    risk_level=existing_assessment.risk_level,
                    insufficient_history=existing_assessment.insufficient_history,
                    signals=cached_signals,
                    feature_contributions=cached_contribs,
                    reasons=[s.description for s in cached_signals],
                    recommendations=list(existing_assessment.recommendations_json or []),
                    limitations=list(existing_assessment.limitations_json or []),
                    model_version=existing_assessment.model_version,
                    evaluated_at=existing_assessment.created_at or datetime.now(timezone.utc),
                )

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

        shap_contribs = self.model_service.explain_single(extracted, top_k=5)
        shap_dicts = [c.to_dict() for c in shap_contribs]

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

        # Persist transaction (with old_balance_org), profile snapshot, assessment, SHAP & alert
        try:
            acct_repo.add_transaction(
                transaction_id=target.transaction_id,
                account_id=target.account_id,
                recipient_id=target.recipient_id,
                step=target.step,
                transaction_type=target.transaction_type,
                amount=target.amount,
                is_fraud_label=None,
                old_balance_org=target.old_balance_org,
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
                shap_contributions=shap_dicts,
            )
            session.flush()
            alert_row = alert_repo.create_alert_if_flagged(
                assessment=assessment_row,
                recipient_id=target.recipient_id,
                amount=target.amount,
            )
            session.commit()
            session.refresh(assessment_row)
            if alert_row is not None:
                session.refresh(alert_row)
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
            alert_id=alert_row.alert_id if alert_row is not None else None,
            fraud_score=risk_output.fraud_score,
            anomaly_score=risk_output.anomaly_score,
            rule_score=risk_output.rule_score,
            risk_score=risk_output.risk_score,
            risk_level=risk_output.risk_level.value,
            insufficient_history=risk_output.insufficient_history,
            signals=signal_items,
            feature_contributions=[FeatureContributionItem(**d) for d in shap_dicts],
            reasons=rec_output.reasons,
            recommendations=rec_output.recommendations,
            limitations=rec_output.limitations,
            model_version=model_scores.model_version,
            evaluated_at=assessment_row.created_at or datetime.now(timezone.utc),
        )

    def list_alerts(
        self,
        session: Session,
        status: str | None = None,
        risk_level: str | None = None,
        sort_by: str = "risk_score",
        sort_order: str = "desc",
        limit: int = 30,
        offset: int = 0,
    ) -> AlertListResponse:
        alert_repo = AlertRepository(session)
        try:
            rows, total, summary = alert_repo.list_alerts(
                status=status,
                risk_level=risk_level,
                sort_by=sort_by,
                sort_order=sort_order,
                limit=limit,
                offset=offset,
            )
        except SQLAlchemyError as exc:
            raise DatabaseOperationError("Không thể tải hàng đợi cảnh báo.") from exc

        items: list[AlertListItem] = []
        for row in rows:
            latest = row.decisions[0] if row.decisions else None
            txn_type = row.transaction.transaction_type if row.transaction else "UNKNOWN"
            step = int(row.transaction.step) if row.transaction else 0
            items.append(
                AlertListItem(
                    alert_id=row.alert_id,
                    assessment_id=row.assessment_id,
                    transaction_id=row.transaction_id,
                    account_id=row.account_id,
                    recipient_id=row.recipient_id,
                    transaction_type=txn_type,
                    amount=float(row.amount),
                    step=step,
                    risk_score=float(row.risk_score),
                    risk_level=row.risk_level,
                    status=row.status,
                    version=int(row.version),
                    decision_count=len(row.decisions),
                    latest_decision=latest.decision if latest else None,
                    latest_reviewed_by=latest.reviewed_by if latest else None,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                )
            )

        return AlertListResponse(
            total=total,
            limit=limit,
            offset=offset,
            summary=AlertSummaryStats(**summary),
            items=items,
        )

    def _build_alert_detail_response(
        self,
        session: Session,
        alert: Alert,
    ) -> AlertDetailResponse:
        acct_repo = AccountRepository(session)
        sender_txns, _ = acct_repo.get_transactions_paginated(
            account_id=alert.account_id, limit=15, offset=0
        )
        recipient_txns = acct_repo.get_recipient_recent_transactions(
            recipient_id=alert.recipient_id, limit=15
        )
        assess = alert.assessment
        txn = alert.transaction

        return AlertDetailResponse(
            alert_id=alert.alert_id,
            assessment_id=alert.assessment_id,
            transaction_id=alert.transaction_id,
            account_id=alert.account_id,
            recipient_id=alert.recipient_id,
            transaction_type=txn.transaction_type if txn else "UNKNOWN",
            amount=float(alert.amount),
            old_balance_org=(
                float(txn.old_balance_org)
                if txn and txn.old_balance_org is not None
                else None
            ),
            step=int(txn.step) if txn else 0,
            fraud_score=float(assess.fraud_score) if assess else 0.0,
            anomaly_score=float(assess.anomaly_score) if assess else 0.0,
            rule_score=float(assess.rule_score) if assess else 0.0,
            risk_score=float(alert.risk_score),
            risk_level=alert.risk_level,
            status=alert.status,
            version=int(alert.version),
            insufficient_history=bool(assess.insufficient_history) if assess else False,
            model_version=str(assess.model_version) if assess else "unknown",
            signals=[
                SignalItem(
                    rule_id=r.rule_id,
                    severity=r.severity,
                    description=r.description,
                )
                for r in (assess.reasons if assess else [])
            ],
            feature_contributions=[
                FeatureContributionItem(**item)
                for item in ((assess.shap_contributions_json if assess else None) or [])
            ],
            recommendations=list((assess.recommendations_json if assess else None) or []),
            limitations=list((assess.limitations_json if assess else None) or []),
            sender_recent_transactions=[_txn_to_history_item(t) for t in sender_txns],
            recipient_recent_transactions=[_txn_to_history_item(t) for t in recipient_txns],
            decisions=[
                AlertDecisionItem(
                    decision_id=d.decision_id,
                    decision=d.decision,
                    note=d.note,
                    reviewed_by=d.reviewed_by,
                    reviewed_at=d.reviewed_at,
                )
                for d in alert.decisions
            ],
            created_at=alert.created_at,
            updated_at=alert.updated_at,
        )

    def get_alert_detail(self, session: Session, alert_id: str) -> AlertDetailResponse:
        alert_repo = AlertRepository(session)
        try:
            alert = alert_repo.get_alert_detail(alert_id)
        except SQLAlchemyError as exc:
            raise DatabaseOperationError("Không thể tải chi tiết cảnh báo.") from exc

        if alert is None:
            raise AlertNotFoundError(alert_id)

        return self._build_alert_detail_response(session, alert)

    def submit_alert_decision(
        self,
        session: Session,
        alert_id: str,
        request: CreateAlertDecisionRequest,
        actor_name: str | None = None,
    ) -> AlertDetailResponse:
        alert_repo = AlertRepository(session)
        try:
            alert = alert_repo.get_alert_detail(alert_id)
        except SQLAlchemyError as exc:
            raise DatabaseOperationError("Không thể tìm thấy cảnh báo để cập nhật.") from exc

        if alert is None:
            raise AlertNotFoundError(alert_id)

        reviewer = (actor_name or request.reviewed_by or "demo").strip() or "demo"
        try:
            alert_repo.record_decision(
                alert=alert,
                decision=request.decision,
                note=request.note,
                reviewed_by=reviewer,
                expected_version=request.expected_version,
            )
            session.commit()
        except AlertVersionConflictError as exc:
            session.rollback()
            raise AppError(
                status_code=409,
                code="VERSION_CONFLICT",
                message=str(exc),
            ) from exc
        except ValueError as exc:
            session.rollback()
            raise AppError(
                status_code=422,
                code="INVALID_DECISION",
                message=str(exc),
            ) from exc
        except SQLAlchemyError as exc:
            session.rollback()
            raise DatabaseOperationError("Không thể lưu quyết định xử lý cảnh báo.") from exc

        session.expire(alert)
        refreshed = alert_repo.get_alert_detail(alert_id)
        assert refreshed is not None
        return self._build_alert_detail_response(session, refreshed)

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
                alert_id=row.alert.alert_id if row.alert is not None else None,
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
                feature_contributions=[
                    FeatureContributionItem(**item)
                    for item in (row.shap_contributions_json or [])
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

        return TransactionHistoryResponse(
            account_id=account_id,
            total=total,
            limit=limit,
            offset=offset,
            items=[_txn_to_history_item(r) for r in rows],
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
