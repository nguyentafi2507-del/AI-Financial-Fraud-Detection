"""Repository for persisting and querying risk assessments and alert reasons."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from database.models import AssessmentReason, RiskAssessment
from src.detection.risk_engine import RiskAssessmentOutput
from src.detection.rule_engine import RuleSignal


class AssessmentRepository:
    """Persistence operations for transaction risk assessments and their structured reasons."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def save_assessment(
        self,
        transaction_id: str,
        account_id: str,
        assessment_output: RiskAssessmentOutput,
        triggered_signals: list[RuleSignal],
        recommendations: list[str],
        limitations: list[str],
        model_version: str,
        shap_contributions: list[dict[str, Any]] | None = None,
    ) -> RiskAssessment:
        record = RiskAssessment(
            transaction_id=str(transaction_id),
            account_id=str(account_id),
            fraud_score=float(assessment_output.fraud_score),
            anomaly_score=float(assessment_output.anomaly_score),
            rule_score=float(assessment_output.rule_score),
            risk_score=float(assessment_output.risk_score),
            risk_level=assessment_output.risk_level.value,
            insufficient_history=bool(assessment_output.insufficient_history),
            model_version=str(model_version),
            recommendations_json=list(recommendations),
            limitations_json=list(limitations),
            shap_contributions_json=list(shap_contributions or []),
        )
        for sig in triggered_signals:
            record.reasons.append(
                AssessmentReason(
                    rule_id=sig.rule_id,
                    description=sig.description,
                    severity=sig.severity.value,
                )
            )
        self.session.add(record)
        return record

    def get_by_transaction_id(self, transaction_id: str) -> RiskAssessment | None:
        stmt = (
            select(RiskAssessment)
            .options(selectinload(RiskAssessment.reasons), selectinload(RiskAssessment.alert))
            .where(RiskAssessment.transaction_id == str(transaction_id))
            .order_by(RiskAssessment.created_at.desc())
            .limit(1)
        )
        return self.session.scalars(stmt).first()

    def get_account_assessments(
        self,
        account_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[RiskAssessment], int]:
        total = int(
            self.session.scalar(
                select(func.count(RiskAssessment.assessment_id)).where(
                    RiskAssessment.account_id == str(account_id)
                )
            )
            or 0
        )
        stmt = (
            select(RiskAssessment)
            .options(
                selectinload(RiskAssessment.reasons),
                selectinload(RiskAssessment.alert),
            )
            .where(RiskAssessment.account_id == str(account_id))
            .order_by(RiskAssessment.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        items = list(self.session.scalars(stmt).all())
        return items, total
