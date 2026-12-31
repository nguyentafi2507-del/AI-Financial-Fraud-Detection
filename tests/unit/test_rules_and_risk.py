"""Unit tests for rule engine, risk assessment fusion, and controlled recommendations."""

from __future__ import annotations

import pandas as pd
import pytest

from src.behavioral.feature_extractor import BehavioralFeatureExtractor, TransactionRecord
from src.detection.risk_engine import RiskAssessmentEngine, RiskConfig, RiskLevel
from src.detection.rule_engine import RuleEngine
from src.recommendations.recommendation_engine import (
    COLD_START_LIMITATION,
    STANDARD_LIMITATION,
    RecommendationEngine,
)


def _established_history() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"transaction_id": "h1", "account_id": "A1", "recipient_id": "R1", "step": 10, "transaction_type": "PAYMENT", "amount": 200.0},
            {"transaction_id": "h2", "account_id": "A1", "recipient_id": "R1", "step": 25, "transaction_type": "PAYMENT", "amount": 220.0},
            {"transaction_id": "h3", "account_id": "A1", "recipient_id": "R2", "step": 40, "transaction_type": "PAYMENT", "amount": 210.0},
            {"transaction_id": "h4", "account_id": "A1", "recipient_id": "R1", "step": 99, "transaction_type": "TRANSFER", "amount": 250.0},
            {"transaction_id": "h5", "account_id": "A1", "recipient_id": "R2", "step": 100, "transaction_type": "TRANSFER", "amount": 240.0},
        ]
    )


def test_rule_engine_triggers_expected_signals_on_suspicious_burst() -> None:
    extractor = BehavioralFeatureExtractor()
    engine = RuleEngine()

    target = TransactionRecord(
        transaction_id="tx-susp",
        account_id="A1",
        recipient_id="R_BRAND_NEW",
        step=100,
        transaction_type="CASH_OUT",
        amount=650_000.0,
        old_balance_org=650_000.0,
    )
    extracted = extractor.extract_for_transaction(target, _established_history())
    result = engine.evaluate(target, extracted)

    triggered_ids = {s.rule_id for s in result.triggered_signals}
    assert "AMOUNT_ABOVE_ACCOUNT_BASELINE" in triggered_ids
    assert "NEW_RECIPIENT" in triggered_ids
    assert "SHORT_INTERVAL_REPEATED_TRANSFERS" in triggered_ids
    assert "LARGE_OUTBOUND_TRANSFER" in triggered_ids
    assert "UNUSUAL_TRANSACTION_TYPE" in triggered_ids
    assert "ACCOUNT_BALANCE_DEPLETION" in triggered_ids
    assert 0.5 <= result.rule_score <= 1.0


def test_rule_engine_detects_recipient_inbound_fan_in() -> None:
    extractor = BehavioralFeatureExtractor()
    engine = RuleEngine()
    history = pd.DataFrame(
        [
            {"transaction_id": "m1", "account_id": "S1", "recipient_id": "C_MULE_1", "step": 100, "transaction_type": "TRANSFER", "amount": 50_000.0},
            {"transaction_id": "m2", "account_id": "S2", "recipient_id": "C_MULE_1", "step": 101, "transaction_type": "TRANSFER", "amount": 60_000.0},
            {"transaction_id": "m3", "account_id": "S3", "recipient_id": "C_MULE_1", "step": 102, "transaction_type": "TRANSFER", "amount": 70_000.0},
        ]
    )
    target = TransactionRecord(
        transaction_id="m4",
        account_id="S_COLD",
        recipient_id="C_MULE_1",
        step=103,
        transaction_type="TRANSFER",
        amount=80_000.0,
        old_balance_org=80_000.0,
    )
    extracted = extractor.extract_for_transaction(target, history)
    result = engine.evaluate(target, extracted)
    triggered_ids = {s.rule_id for s in result.triggered_signals}
    assert "RECIPIENT_HIGH_INBOUND_VELOCITY" in triggered_ids
    assert "ACCOUNT_BALANCE_DEPLETION" in triggered_ids
    assert result.rule_score >= 0.60


def test_rule_engine_cold_start_does_not_inflate_score() -> None:
    extractor = BehavioralFeatureExtractor()
    engine = RuleEngine()
    target = TransactionRecord("tx-c", "NEW_ACC", "R1", step=10, transaction_type="PAYMENT", amount=150.0)
    extracted = extractor.extract_for_transaction(target, None)
    result = engine.evaluate(target, extracted)

    triggered_ids = {s.rule_id for s in result.triggered_signals}
    assert "INSUFFICIENT_HISTORY" in triggered_ids
    assert result.rule_score == 0.0


def test_risk_engine_weights_and_levels() -> None:
    with pytest.raises(ValueError, match="sum to 1.0"):
        RiskConfig(w_fraud=0.5, w_anomaly=0.5, w_rules=0.2).validate()

    engine = RiskAssessmentEngine(
        RiskConfig(w_fraud=0.5, w_anomaly=0.3, w_rules=0.2, unusual_threshold=0.4, high_risk_threshold=0.7)
    )
    low = engine.assess(0.1, 0.1, 0.0)
    mid = engine.assess(0.6, 0.4, 0.2)
    high = engine.assess(0.9, 0.85, 0.8)

    assert low.risk_level == RiskLevel.NORMAL
    assert mid.risk_level == RiskLevel.UNUSUAL
    assert high.risk_level == RiskLevel.HIGH_RISK
    assert all(level.value != "CONFIRMED_FRAUD" for level in RiskLevel)


def test_recommendation_engine_responsible_phrasing() -> None:
    risk_engine = RiskAssessmentEngine()
    rec_engine = RecommendationEngine()

    high_out = risk_engine.assess(0.95, 0.90, 0.80, insufficient_history=True)
    rec = rec_engine.generate(high_out, triggered_signals=[])

    joined = " ".join(rec.reasons + rec.recommendations + rec.limitations).lower()
    assert STANDARD_LIMITATION in rec.limitations
    assert COLD_START_LIMITATION in rec.limitations
    assert "confirmed fraud" not in joined
    assert "account locked" not in joined
    assert "auto-blocked" not in joined
