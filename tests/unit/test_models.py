"""Unit tests for XGBoost, GRU Autoencoder, and HybridModelService artifact contracts."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.behavioral.feature_extractor import BehavioralFeatureExtractor, TransactionRecord
from src.behavioral.schema import FeatureSchemaMismatchError, get_default_feature_schema
from src.data.preprocessing import clean_transactions, temporal_train_val_test_split
from src.models.base import ModelArtifactError
from src.models.gru_autoencoder import GRUAnomalyPredictor, GRUTrainingConfig
from src.models.inference import HybridModelService
from src.models.xgboost_model import XGBoostFraudPredictor, XGBoostTrainingConfig


def test_xgboost_and_gru_save_load_and_predict_contract(
    tmp_path: Path, synthetic_paysim_df: pd.DataFrame
) -> None:
    cleaned = clean_transactions(synthetic_paysim_df, include_target=True)
    split = temporal_train_val_test_split(cleaned)
    schema = get_default_feature_schema()
    extractor = BehavioralFeatureExtractor(schema=schema)
    batch = extractor.extract_batch(cleaned)

    tr_mask = (cleaned["step"] <= split.train_end_step).to_numpy()
    va_mask = ((cleaned["step"] > split.train_end_step) & (cleaned["step"] <= split.val_end_step)).to_numpy()
    te_mask = (cleaned["step"] > split.val_end_step).to_numpy()
    y = cleaned["is_fraud"].to_numpy(dtype=int)

    # XGBoost round-trip
    xgb_model = XGBoostFraudPredictor()
    xgb_model.fit(
        batch.tabular_df.loc[tr_mask],
        y[tr_mask],
        batch.tabular_df.loc[va_mask],
        y[va_mask],
        schema=schema,
        config=XGBoostTrainingConfig(n_estimators=20),
    )
    ml_dir = tmp_path / "ml"
    xgb_model.save_artifacts(ml_dir)

    reloaded_xgb = XGBoostFraudPredictor()
    reloaded_xgb.load_artifacts(ml_dir)
    xgb_preds = reloaded_xgb.predict(batch.tabular_df.loc[te_mask])
    assert xgb_preds.shape == (int(te_mask.sum()),)
    assert np.all(np.isfinite(xgb_preds))
    assert float(xgb_preds.min()) >= 0.0 and float(xgb_preds.max()) <= 1.0

    # Schema mismatch must fail fast
    bad_df = batch.tabular_df.loc[te_mask].copy()
    bad_df = bad_df[list(reversed(bad_df.columns))]
    with pytest.raises(FeatureSchemaMismatchError):
        reloaded_xgb.predict(bad_df)

    # GRU Autoencoder round-trip
    gru_model = GRUAnomalyPredictor()
    gru_model.fit(
        batch.sequences[tr_mask],
        batch.sequence_masks[tr_mask],
        y[tr_mask],
        batch.sequences[va_mask],
        batch.sequence_masks[va_mask],
        y[va_mask],
        schema=schema,
        config=GRUTrainingConfig(epochs=2),
    )
    dl_dir = tmp_path / "dl"
    gru_model.save_artifacts(dl_dir)

    reloaded_gru = GRUAnomalyPredictor()
    reloaded_gru.load_artifacts(dl_dir)
    assert reloaded_gru.normalization_mode == "log10_sigmoid"
    gru_preds = reloaded_gru.predict(batch.sequences[te_mask], batch.sequence_masks[te_mask])
    assert gru_preds.shape == (int(te_mask.sum()),)
    assert np.all(np.isfinite(gru_preds))
    assert float(gru_preds.min()) >= 0.0 and float(gru_preds.max()) <= 1.0
    # Verify log10 normalization spreads anomaly scores instead of collapsing to 0.50
    assert float(np.std(gru_preds)) > 0.01


def test_hybrid_service_fails_loudly_when_artifacts_missing(tmp_path: Path) -> None:
    svc = HybridModelService(tmp_path / "missing_ml", tmp_path / "missing_dl")
    assert svc.load_all(raise_on_missing=False) is False
    assert svc.is_ready is False
    assert svc.status_dict() == {"xgboost": "not_loaded", "gru_autoencoder": "not_loaded"}

    extractor = BehavioralFeatureExtractor()
    extracted = extractor.extract_for_transaction(
        TransactionRecord("t1", "a1", "r1", 1, "PAYMENT", 50.0), None
    )
    with pytest.raises(ModelArtifactError):
        svc.predict_single(extracted)
