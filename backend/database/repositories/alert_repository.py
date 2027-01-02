"""Repository for analyst alert triage queue and append-only decision audit log."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from database.models import Alert, AlertDecision, RiskAssessment

VALID_DECISIONS = {"SUSPICIOUS", "FALSE_ALARM", "NEEDS_REVIEW"}


class AlertVersionConflictError(Exception):
    """Raised when optimistic locking detects a concurrent alert update."""

    def __init__(self, expected_version: int, actual_version: int) -> None:
        super().__init__(
            f"Cảnh báo đã được chuyên viên khác cập nhật (version hiện tại: {actual_version}, bạn gửi: {expected_version}). "
            "Vui lòng tải lại trước khi lưu quyết định."
        )
        self.expected_version = expected_version
        self.actual_version = actual_version


class AlertRepository:
    """Data-access layer for alert queue filtering, sorting, and append-only decisions."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def create_alert_if_flagged(
        self,
        assessment: RiskAssessment,
        recipient_id: str,
        amount: float,
    ) -> Alert | None:
        """Create an OPEN alert for UNUSUAL or HIGH_RISK assessments (idempotent per assessment)."""
        if assessment.risk_level not in {"UNUSUAL", "HIGH_RISK"}:
            return None

        existing = self.session.scalars(
            select(Alert).where(Alert.assessment_id == assessment.assessment_id)
        ).first()
        if existing is not None:
            return existing

        alert = Alert(
            assessment_id=assessment.assessment_id,
            transaction_id=assessment.transaction_id,
            account_id=assessment.account_id,
            recipient_id=str(recipient_id),
            amount=Decimal(f"{float(amount):.2f}"),
            risk_score=float(assessment.risk_score),
            risk_level=str(assessment.risk_level),
            status="OPEN",
            version=1,
        )
        self.session.add(alert)
        return alert

    def get_alert_detail(self, alert_id: str) -> Alert | None:
        stmt = (
            select(Alert)
            .options(
                selectinload(Alert.assessment).selectinload(RiskAssessment.reasons),
                selectinload(Alert.transaction),
                selectinload(Alert.decisions),
            )
            .where(Alert.alert_id == str(alert_id))
        )
        return self.session.scalars(stmt).first()

    def list_alerts(
        self,
        status: str | None = None,
        risk_level: str | None = None,
        sort_by: str = "risk_score",
        sort_order: str = "desc",
        limit: int = 30,
        offset: int = 0,
    ) -> tuple[list[Alert], int, dict[str, int]]:
        """List filtered, sorted alerts along with global queue KPI counters."""
        # Global queue summary counts (independent of current filter)
        status_rows = self.session.execute(
            select(Alert.status, func.count(Alert.alert_id)).group_by(Alert.status)
        ).all()
        level_rows = self.session.execute(
            select(Alert.risk_level, func.count(Alert.alert_id)).group_by(Alert.risk_level)
        ).all()
        status_map = {str(k): int(v) for k, v in status_rows}
        level_map = {str(k): int(v) for k, v in level_rows}
        summary = {
            "total_all": sum(status_map.values()),
            "open_count": status_map.get("OPEN", 0),
            "in_review_count": status_map.get("IN_REVIEW", 0),
            "closed_count": status_map.get("CLOSED", 0),
            "high_risk_count": level_map.get("HIGH_RISK", 0),
            "unusual_count": level_map.get("UNUSUAL", 0),
        }

        base_filter: list[Any] = []
        if status and status.upper() != "ALL":
            base_filter.append(Alert.status == status.upper())
        if risk_level and risk_level.upper() != "ALL":
            base_filter.append(Alert.risk_level == risk_level.upper())

        count_stmt = select(func.count(Alert.alert_id))
        for cond in base_filter:
            count_stmt = count_stmt.where(cond)
        total = int(self.session.scalar(count_stmt) or 0)

        sort_col_map = {
            "risk_score": Alert.risk_score,
            "amount": Alert.amount,
            "created_at": Alert.created_at,
        }
        sort_col = sort_col_map.get(sort_by, Alert.risk_score)
        order_expr = sort_col.asc() if sort_order.lower() == "asc" else sort_col.desc()

        stmt = (
            select(Alert)
            .options(
                selectinload(Alert.decisions),
                selectinload(Alert.transaction),
            )
            .order_by(order_expr, Alert.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        for cond in base_filter:
            stmt = stmt.where(cond)

        items = list(self.session.scalars(stmt).all())
        return items, total, summary

    def record_decision(
        self,
        alert: Alert,
        decision: str,
        note: str | None,
        reviewed_by: str,
        expected_version: int | None = None,
    ) -> AlertDecision:
        """Append a new analyst decision without overwriting previous records; enforces optimistic lock."""
        norm_decision = str(decision).strip().upper()
        if norm_decision not in VALID_DECISIONS:
            raise ValueError(
                f"Invalid decision '{decision}'. Allowed: {sorted(VALID_DECISIONS)}"
            )

        if expected_version is not None and int(expected_version) != int(alert.version):
            raise AlertVersionConflictError(
                expected_version=int(expected_version),
                actual_version=int(alert.version),
            )

        entry = AlertDecision(
            alert_id=alert.alert_id,
            decision=norm_decision,
            note=note.strip() if note and note.strip() else None,
            reviewed_by=str(reviewed_by).strip() or "demo",
            reviewed_at=datetime.now(timezone.utc),
        )
        self.session.add(entry)
        self.session.flush()

        # Update alert workflow state & bump optimistic lock version
        if norm_decision == "NEEDS_REVIEW":
            alert.status = "IN_REVIEW"
        else:
            alert.status = "CLOSED"
        alert.version = int(alert.version) + 1
        alert.updated_at = datetime.now(timezone.utc)
        return entry
