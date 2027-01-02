"""Strict Pydantic schemas aligned with docs/08_api_specification.md."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.common.config import ALLOWED_TRANSACTION_TYPES


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    detail: ErrorDetail


class HealthResponse(BaseModel):
    status: str
    database: str
    models: dict[str, str]


class TransactionEvaluateRequest(BaseModel):
    """Client payload to evaluate a single transaction.

    `extra="forbid"` blocks clients from injecting offline labels like `isFraud`.
    """

    model_config = ConfigDict(extra="forbid")

    transaction_id: str = Field(..., min_length=1, max_length=128)
    account_id: str = Field(..., min_length=1, max_length=128)
    recipient_id: str = Field(..., min_length=1, max_length=128)
    step: int = Field(..., ge=0, le=10_000_000)
    transaction_type: str = Field(..., min_length=1, max_length=32)
    amount: float = Field(..., ge=0.0)
    old_balance_org: float | None = Field(default=None, ge=0.0)

    @field_validator("transaction_id", "account_id", "recipient_id")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Identifier must not be empty or whitespace.")
        return cleaned

    @field_validator("amount")
    @classmethod
    def validate_finite_amount(cls, value: float) -> float:
        if not math.isfinite(value) or value < 0.0:
            raise ValueError("Amount must be a finite, non-negative number.")
        return float(value)

    @field_validator("old_balance_org")
    @classmethod
    def validate_finite_balance(cls, value: float | None) -> float | None:
        if value is None:
            return None
        if not math.isfinite(value) or value < 0.0:
            raise ValueError("old_balance_org must be a finite, non-negative number.")
        return float(value)

    @field_validator("transaction_type")
    @classmethod
    def validate_transaction_type(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in ALLOWED_TRANSACTION_TYPES:
            raise ValueError(
                f"INVALID_TRANSACTION_TYPE: '{value}' is not in {list(ALLOWED_TRANSACTION_TYPES)}"
            )
        return normalized


class SignalItem(BaseModel):
    rule_id: str
    severity: str
    description: str
    observed_value: float | str | None = None
    baseline_value: float | str | None = None


class FeatureContributionItem(BaseModel):
    feature: str
    label_vi: str
    feature_value: float
    shap_value: float
    direction: str  # "increase_risk" | "decrease_risk"
    summary_vi: str


class TransactionEvaluateResponse(BaseModel):
    assessment_id: str
    transaction_id: str
    account_id: str
    alert_id: str | None = None
    fraud_score: float
    anomaly_score: float
    rule_score: float
    risk_score: float
    risk_level: str
    insufficient_history: bool
    signals: list[SignalItem]
    feature_contributions: list[FeatureContributionItem] = Field(default_factory=list)
    reasons: list[str]
    recommendations: list[str]
    limitations: list[str]
    model_version: str
    evaluated_at: datetime


class AccountProfileResponse(BaseModel):
    account_id: str
    as_of_step: int | None
    history_count: int
    insufficient_history: bool
    avg_amount: float
    std_amount: float
    median_amount: float
    p90_amount: float
    max_amount: float
    transaction_type_distribution: dict[str, float]
    unique_recipients_count: int
    top_recipients: list[dict[str, Any]]
    avg_time_gap: float | None
    last_observed_step: int | None
    recent_txn_count_24h: int
    recent_total_amount_24h: float
    feature_version: str


class AssessmentHistoryItem(BaseModel):
    assessment_id: str
    transaction_id: str
    account_id: str
    alert_id: str | None = None
    fraud_score: float
    anomaly_score: float
    rule_score: float
    risk_score: float
    risk_level: str
    insufficient_history: bool
    model_version: str
    signals: list[SignalItem]
    feature_contributions: list[FeatureContributionItem] = Field(default_factory=list)
    recommendations: list[str]
    limitations: list[str]
    created_at: datetime


class AssessmentHistoryResponse(BaseModel):
    account_id: str
    total: int
    limit: int
    offset: int
    items: list[AssessmentHistoryItem]


class TransactionHistoryItem(BaseModel):
    transaction_id: str
    account_id: str
    recipient_id: str
    step: int
    transaction_type: str
    amount: float
    old_balance_org: float | None = None
    created_at: datetime


class TransactionHistoryResponse(BaseModel):
    account_id: str
    total: int
    limit: int
    offset: int
    items: list[TransactionHistoryItem]


class AccountSummaryItem(BaseModel):
    account_id: str
    created_at: datetime


class AccountListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[AccountSummaryItem]
