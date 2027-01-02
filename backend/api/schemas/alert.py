"""Pydantic schemas for internal bank analyst Alert Triage Queue & Decisions."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from api.schemas.transaction import (
    FeatureContributionItem,
    SignalItem,
    TransactionHistoryItem,
)

ALLOWED_ALERT_DECISIONS = ("SUSPICIOUS", "FALSE_ALARM", "NEEDS_REVIEW")


class AlertSummaryStats(BaseModel):
    total_all: int
    open_count: int
    in_review_count: int
    closed_count: int
    high_risk_count: int
    unusual_count: int


class AlertListItem(BaseModel):
    alert_id: str
    assessment_id: str
    transaction_id: str
    account_id: str
    recipient_id: str
    transaction_type: str
    amount: float
    step: int
    risk_score: float
    risk_level: str
    status: str  # OPEN | IN_REVIEW | CLOSED
    version: int
    decision_count: int
    latest_decision: str | None = None
    latest_reviewed_by: str | None = None
    created_at: datetime
    updated_at: datetime


class AlertListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    summary: AlertSummaryStats
    items: list[AlertListItem]


class AlertDecisionItem(BaseModel):
    decision_id: str
    decision: str  # SUSPICIOUS | FALSE_ALARM | NEEDS_REVIEW
    note: str | None = None
    reviewed_by: str
    reviewed_at: datetime


class AlertDetailResponse(BaseModel):
    alert_id: str
    assessment_id: str
    transaction_id: str
    account_id: str
    recipient_id: str
    transaction_type: str
    amount: float
    old_balance_org: float | None = None
    step: int
    fraud_score: float
    anomaly_score: float
    rule_score: float
    risk_score: float
    risk_level: str
    status: str
    version: int
    insufficient_history: bool
    model_version: str
    signals: list[SignalItem]
    feature_contributions: list[FeatureContributionItem] = Field(default_factory=list)
    recommendations: list[str]
    limitations: list[str]
    sender_recent_transactions: list[TransactionHistoryItem] = Field(default_factory=list)
    recipient_recent_transactions: list[TransactionHistoryItem] = Field(default_factory=list)
    decisions: list[AlertDecisionItem] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class CreateAlertDecisionRequest(BaseModel):
    """Analyst decision submission with optimistic concurrency control."""

    model_config = ConfigDict(extra="forbid")

    decision: str = Field(..., min_length=1, max_length=32)
    note: str | None = Field(default=None, max_length=1000)
    expected_version: int | None = Field(default=None, ge=1)
    reviewed_by: str | None = Field(default=None, max_length=128)

    @field_validator("decision")
    @classmethod
    def validate_decision(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in ALLOWED_ALERT_DECISIONS:
            raise ValueError(
                f"INVALID_DECISION: '{value}' không hợp lệ. Chỉ chấp nhận: {list(ALLOWED_ALERT_DECISIONS)}."
            )
        return normalized
