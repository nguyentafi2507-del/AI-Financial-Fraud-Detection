"""SQLAlchemy 2.0 ORM schema supporting full analyst alert workflow & audit trail."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

PortableJSON = JSON().with_variant(JSONB, "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid_str() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    """Base declarative class for all project ORM models."""


class AnalystUser(Base):
    """Internal bank analyst/admin accounts for authenticated alert triage & audit trail."""

    __tablename__ = "users"

    user_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(128))
    password_hash: Mapped[str] = mapped_column(String(256))
    role: Mapped[str] = mapped_column(String(32), default="analyst")  # analyst | admin
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Account(Base):
    __tablename__ = "accounts"

    account_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    account_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        "metadata", PortableJSON, nullable=True
    )

    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )
    profile_snapshots: Mapped[list["AccountProfileSnapshot"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )
    assessments: Mapped[list["RiskAssessment"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        Index("ix_transactions_account_step", "account_id", "step"),
        Index("ix_transactions_recipient_step", "recipient_id", "step"),
        Index("ix_transactions_created_at", "created_at"),
    )

    transaction_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    account_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("accounts.account_id", ondelete="CASCADE"), index=True
    )
    recipient_id: Mapped[str] = mapped_column(String(128), index=True)
    step: Mapped[int] = mapped_column(Integer, index=True)
    transaction_type: Mapped[str] = mapped_column(String(32))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    # Pre-transaction sender balance (audited, strictly known prior to settlement)
    old_balance_org: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 2), nullable=True, default=None
    )
    # Offline evaluation label ONLY — never read by inference pipeline.
    is_fraud_label: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    account: Mapped["Account"] = relationship(back_populates="transactions")
    assessments: Mapped[list["RiskAssessment"]] = relationship(
        back_populates="transaction", cascade="all, delete-orphan"
    )


class AccountProfileSnapshot(Base):
    __tablename__ = "account_profiles"
    __table_args__ = (
        Index("ix_account_profiles_account_step", "account_id", "as_of_step"),
    )

    profile_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    account_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("accounts.account_id", ondelete="CASCADE"), index=True
    )
    as_of_step: Mapped[int] = mapped_column(Integer)
    profile_json: Mapped[dict[str, Any]] = mapped_column(PortableJSON)
    feature_version: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    account: Mapped["Account"] = relationship(back_populates="profile_snapshots")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    __table_args__ = (
        Index("ix_risk_assessments_account_created", "account_id", "created_at"),
    )

    assessment_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    transaction_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("transactions.transaction_id", ondelete="CASCADE"), index=True
    )
    account_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("accounts.account_id", ondelete="CASCADE"), index=True
    )
    fraud_score: Mapped[float] = mapped_column(Float)
    anomaly_score: Mapped[float] = mapped_column(Float)
    rule_score: Mapped[float] = mapped_column(Float)
    risk_score: Mapped[float] = mapped_column(Float)
    risk_level: Mapped[str] = mapped_column(String(32))
    insufficient_history: Mapped[bool] = mapped_column(Boolean, default=False)
    model_version: Mapped[str] = mapped_column(String(64))
    recommendations_json: Mapped[list[str]] = mapped_column(PortableJSON, default=list)
    limitations_json: Mapped[list[str]] = mapped_column(PortableJSON, default=list)
    shap_contributions_json: Mapped[list[dict[str, Any]]] = mapped_column(
        PortableJSON, default=list
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )

    transaction: Mapped["Transaction"] = relationship(back_populates="assessments")
    account: Mapped["Account"] = relationship(back_populates="assessments")
    reasons: Mapped[list["AssessmentReason"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    alert: Mapped["Alert | None"] = relationship(
        back_populates="assessment", uselist=False, cascade="all, delete-orphan"
    )


class AssessmentReason(Base):
    __tablename__ = "assessment_reasons"

    reason_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    assessment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("risk_assessments.assessment_id", ondelete="CASCADE"), index=True
    )
    rule_id: Mapped[str] = mapped_column(String(128))
    description: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(16))

    assessment: Mapped["RiskAssessment"] = relationship(back_populates="reasons")


class Alert(Base):
    """Triage queue record automatically created for UNUSUAL and HIGH_RISK assessments."""

    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_status_risk", "status", "risk_score"),
        Index("ix_alerts_level_created", "risk_level", "created_at"),
    )

    alert_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    assessment_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("risk_assessments.assessment_id", ondelete="CASCADE"),
        unique=True,
        index=True,
    )
    transaction_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("transactions.transaction_id", ondelete="CASCADE"), index=True
    )
    account_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("accounts.account_id", ondelete="CASCADE"), index=True
    )
    recipient_id: Mapped[str] = mapped_column(String(128), index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    risk_score: Mapped[float] = mapped_column(Float, index=True)
    risk_level: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(24), default="OPEN", index=True)  # OPEN | IN_REVIEW | CLOSED
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    assessment: Mapped["RiskAssessment"] = relationship(back_populates="alert")
    transaction: Mapped["Transaction"] = relationship()
    decisions: Mapped[list["AlertDecision"]] = relationship(
        back_populates="alert",
        cascade="all, delete-orphan",
        order_by="AlertDecision.reviewed_at.desc()",
    )


class AlertDecision(Base):
    """Append-only human analyst review decision audit trail (never overwritten)."""

    __tablename__ = "alert_decisions"
    __table_args__ = (
        Index("ix_alert_decisions_alert_time", "alert_id", "reviewed_at"),
    )

    decision_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    alert_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("alerts.alert_id", ondelete="CASCADE"), index=True
    )
    # Allowed values: SUSPICIOUS | FALSE_ALARM | NEEDS_REVIEW (never CONFIRMED_FRAUD)
    decision: Mapped[str] = mapped_column(String(32), index=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    reviewed_by: Mapped[str] = mapped_column(String(128), default="demo")
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )

    alert: Mapped["Alert"] = relationship(back_populates="decisions")
