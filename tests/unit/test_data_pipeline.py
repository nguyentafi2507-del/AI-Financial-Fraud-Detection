"""Unit tests for data loading, schema validation, leakage removal, and temporal split."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.common.config import AUDITED_EXCLUDED_BALANCE_COLUMNS, PROHIBITED_INFERENCE_COLUMNS
from src.data.loader import DataSchemaError, PaySimDataLoader
from src.data.preprocessing import (
    TemporalSplitConfig,
    clean_transactions,
    drop_leakage_columns,
    temporal_train_val_test_split,
)


def test_loader_validates_csv_and_builds_integrity_report(
    tmp_path: Path, synthetic_paysim_df: pd.DataFrame
) -> None:
    csv_path = tmp_path / "paysim_sample.csv"
    synthetic_paysim_df.to_csv(csv_path, index=False)

    loader = PaySimDataLoader(strict_types=True)
    df, report = loader.load_csv(csv_path)

    assert len(df) == len(synthetic_paysim_df)
    assert report.row_count == len(synthetic_paysim_df)
    assert report.column_count == 11
    assert report.fraud_count == int(synthetic_paysim_df["isFraud"].sum())
    assert len(report.sha256_prefix) == 16


def test_loader_rejects_missing_columns(synthetic_paysim_df: pd.DataFrame) -> None:
    bad_df = synthetic_paysim_df.drop(columns=["amount"])
    loader = PaySimDataLoader()
    with pytest.raises(DataSchemaError, match="Missing required PaySim columns"):
        loader.validate_raw_dataframe(bad_df)


def test_loader_rejects_negative_amount_and_unknown_type(
    synthetic_paysim_df: pd.DataFrame,
) -> None:
    loader = PaySimDataLoader(strict_types=True)

    neg_df = synthetic_paysim_df.head(10).copy()
    neg_df.loc[0, "amount"] = -10.0
    with pytest.raises(DataSchemaError, match="negative values"):
        loader.validate_raw_dataframe(neg_df)

    bad_type_df = synthetic_paysim_df.head(10).copy()
    bad_type_df.loc[0, "type"] = "CRYPTO_WIRE"
    with pytest.raises(DataSchemaError, match="Unsupported transaction types"):
        loader.validate_raw_dataframe(bad_type_df)


def test_clean_transactions_drops_leakage_columns_and_sorts_stably(
    synthetic_paysim_df: pd.DataFrame,
) -> None:
    shuffled = synthetic_paysim_df.sample(frac=1.0, random_state=7).reset_index(drop=True)
    cleaned = clean_transactions(shuffled, include_target=True)

    assert cleaned["step"].is_monotonic_increasing
    for col in PROHIBITED_INFERENCE_COLUMNS + AUDITED_EXCLUDED_BALANCE_COLUMNS:
        assert col not in cleaned.columns

    stripped = drop_leakage_columns(cleaned)
    assert "is_fraud" not in stripped.columns


def test_temporal_split_has_strict_non_overlapping_steps(
    synthetic_paysim_df: pd.DataFrame,
) -> None:
    cleaned = clean_transactions(synthetic_paysim_df, include_target=True)
    split = temporal_train_val_test_split(cleaned, TemporalSplitConfig(0.7, 0.15, 0.15))

    assert int(split.train_df["step"].max()) < int(split.val_df["step"].min())
    assert int(split.val_df["step"].max()) < int(split.test_df["step"].min())
    assert len(split.train_df) + len(split.val_df) + len(split.test_df) == len(cleaned)
    for name in ("train", "val", "test"):
        assert split.summaries[name].fraud_count >= 1
