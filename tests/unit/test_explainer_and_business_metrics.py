"""Unit tests for native TreeSHAP explainability and banking business metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.behavioral.feature_extractor import BehavioralFeatureExtractor, TransactionRecord
from src.data.preprocessing import clean_transactions
from src.models.evaluation import compute_business_metrics
from src.models.explainer import FEATURE_LABELS_VI, explain_xgboost_single
from src.models.xgboost_model import XGBoostFraudPredictor, XGBoostTrainingConfig


def test_compute_business_metrics_amount_recall_and_precision_at_k() -> None:
    y_true = np.array([1, 1, 0, 0, 1, 0], dtype=int)
    scores = np.array([0.95, 0.85, 0.70, 0.20, 0.30, 0.10], dtype=np.float64)
    amounts = np.array([1_000_000.0, 500_000.0, 20_000.0, 10_000.0, 500_000.0, 5_000.0])

    biz = compute_business_metrics(
        y_true=y_true,
        scores=scores,
        amounts=amounts,
        threshold=0.50,
        top_k_values=(2, 3, 10),
    )

    # Total fraud amount = 1M + 500k + 500k = 2M; caught (>=0.5) = 1M + 500k = 1.5M -> 75%
    assert biz["total_fraud_amount"] == 2_000_000.0
    assert biz["caught_fraud_amount"] == 1_500_000.0
    assert biz["fraud_amount_recall"] == 0.75
    # Sorted scores: idx 0 (y=1), idx 1 (y=1), idx 2 (y=0), idx 4 (y=1), idx 3 (y=0), idx 5 (y=0)
    assert biz["precision_at_k"]["top_2"] == 1.0
    assert abs(biz["precision_at_k"]["top_3"] - (2 / 3)) < 1e-3
    assert biz["precision_at_k"]["top_10"] == 0.5


def test_tree_shap_explain_xgboost_single(synthetic_paysim_df: pd.DataFrame) -> None:
    prepared = clean_transactions(synthetic_paysim_df, include_target=True)
    extractor = BehavioralFeatureExtractor()
    batch = extractor.extract_batch(prepared)
    y = prepared["is_fraud"].to_numpy(dtype=int)

    split = int(len(y) * 0.75)
    predictor = XGBoostFraudPredictor()
    predictor.fit(
        X_train=batch.tabular_df.iloc[:split],
        y_train=y[:split],
        X_val=batch.tabular_df.iloc[split:],
        y_val=y[split:],
        schema=batch.schema,
        config=XGBoostTrainingConfig(
            n_estimators=20,
            max_depth=3,
            early_stopping_rounds=None,
            device="cpu",
        ),
    )

    # Every schema feature must have a Vietnamese label
    for fname in batch.schema.tabular_features:
        assert fname in FEATURE_LABELS_VI

    target = TransactionRecord(
        transaction_id="shap-tx-1",
        account_id="C_ACC_000",
        recipient_id="C_NEW_SUSPICIOUS",
        step=500,
        transaction_type="TRANSFER",
        amount=950_000.0,
        old_balance_org=950_000.0,
    )
    extracted = extractor.extract_for_transaction(target, prepared.iloc[:20])
    contribs = explain_xgboost_single(predictor, extracted, top_k=5)

    assert 1 <= len(contribs) <= 5
    for item in contribs:
        assert item.feature in batch.schema.tabular_features
        assert item.label_vi
        assert item.direction in {"increase_risk", "decrease_risk"}
        assert np.isfinite(item.shap_value)
        assert item.summary_vi
