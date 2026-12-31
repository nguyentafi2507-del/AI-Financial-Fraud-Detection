"""Reproducible cleaning, leakage removal, and temporal train/val/test splitting."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd

from src.common.config import (
    ALLOWED_TRANSACTION_TYPES,
    AUDITED_EXCLUDED_BALANCE_COLUMNS,
    PROHIBITED_INFERENCE_COLUMNS,
)
from src.common.logging_config import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class TemporalSplitConfig:
    """Configuration for chronological train / validation / test partitioning."""

    train_ratio: float = 0.70
    val_ratio: float = 0.15
    test_ratio: float = 0.15
    min_positive_per_split: int = 1

    def validate(self) -> None:
        total = self.train_ratio + self.val_ratio + self.test_ratio
        if not np.isclose(total, 1.0, atol=1e-6):
            raise ValueError(f"Split ratios must sum to 1.0, got {total:.6f}")
        if min(self.train_ratio, self.val_ratio, self.test_ratio) <= 0:
            raise ValueError("All split ratios must be strictly positive.")


@dataclass(frozen=True)
class SplitSummary:
    """Descriptive statistics for one temporal partition."""

    name: str
    row_count: int
    min_step: int
    max_step: int
    fraud_count: int
    fraud_rate: float


@dataclass
class TemporalSplitResult:
    """Container holding chronologically partitioned dataframes and audit metadata."""

    train_df: pd.DataFrame
    val_df: pd.DataFrame
    test_df: pd.DataFrame
    train_end_step: int
    val_end_step: int
    summaries: dict[str, SplitSummary]

    def metadata(self) -> dict[str, Any]:
        return {
            "train_end_step": self.train_end_step,
            "val_end_step": self.val_end_step,
            "splits": {name: asdict(summary) for name, summary in self.summaries.items()},
        }


def clean_transactions(
    df: pd.DataFrame,
    include_target: bool = True,
) -> pd.DataFrame:
    """Normalize raw PaySim schema to canonical transaction columns sorted stably by step.

    The output intentionally excludes post-hoc and audited balance columns so downstream
    behavioral extraction cannot accidentally read leakage fields.
    """
    working = df.copy()

    rename_map = {
        "nameOrig": "account_id",
        "nameDest": "recipient_id",
        "type": "transaction_type",
        "oldbalanceOrg": "old_balance_org",
        "isFraud": "is_fraud",
    }
    working = working.rename(columns={k: v for k, v in rename_map.items() if k in working.columns})

    required = ["step", "transaction_type", "amount", "account_id", "recipient_id"]
    missing = [col for col in required if col not in working.columns]
    if missing:
        raise ValueError(f"Missing required canonical columns after rename: {missing}")

    working["step"] = pd.to_numeric(working["step"], errors="raise").astype(int)
    working["amount"] = pd.to_numeric(working["amount"], errors="raise").astype(float)
    working["transaction_type"] = working["transaction_type"].astype(str).str.strip().str.upper()
    working["account_id"] = working["account_id"].astype(str).str.strip()
    working["recipient_id"] = working["recipient_id"].astype(str).str.strip()

    has_old_balance = "old_balance_org" in working.columns
    if has_old_balance:
        working["old_balance_org"] = pd.to_numeric(working["old_balance_org"], errors="raise").astype(float)
        valid_bal = working["old_balance_org"].dropna()
        if not np.all(np.isfinite(valid_bal)) or (valid_bal < 0).any():
            raise ValueError("Invalid negative or non-finite old_balance_org encountered during cleaning.")

    # Validate finite non-negative amounts and valid types
    if not np.all(np.isfinite(working["amount"])) or (working["amount"] < 0).any():
        raise ValueError("Invalid negative or non-finite amount encountered during cleaning.")

    invalid_types = set(working["transaction_type"].unique()) - set(ALLOWED_TRANSACTION_TYPES)
    if invalid_types:
        raise ValueError(f"Invalid transaction types after normalization: {sorted(invalid_types)}")

    # Stable chronological sort: preserves deterministic order for same-step events
    working["_source_row_idx"] = np.arange(len(working), dtype=np.int64)
    working = working.sort_values(
        by=["step", "_source_row_idx"], kind="mergesort"
    ).reset_index(drop=True)

    if "transaction_id" not in working.columns:
        working["transaction_id"] = [f"tx-{i:08d}" for i in range(len(working))]
    else:
        working["transaction_id"] = working["transaction_id"].astype(str).str.strip()

    working["event_order"] = np.arange(len(working), dtype=np.int64)

    keep_cols = [
        "transaction_id",
        "account_id",
        "recipient_id",
        "step",
        "transaction_type",
        "amount",
        "event_order",
    ]
    if has_old_balance:
        keep_cols.append("old_balance_org")
    if include_target and "is_fraud" in working.columns:
        working["is_fraud"] = working["is_fraud"].astype(int)
        keep_cols.append("is_fraud")

    cleaned = working[keep_cols].copy()
    return cleaned


def drop_leakage_columns(df: pd.DataFrame, drop_audited_balances: bool = True) -> pd.DataFrame:
    """Explicitly strip prohibited target/post-hoc columns from a feature candidate dataframe."""
    to_drop = set(PROHIBITED_INFERENCE_COLUMNS) | {"is_fraud", "is_fraud_label"}
    if drop_audited_balances:
        to_drop |= set(AUDITED_EXCLUDED_BALANCE_COLUMNS)
    existing = [col for col in df.columns if col in to_drop]
    if existing:
        logger.info("Dropped prohibited/audited columns", extra={"dropped": existing})
    return df.drop(columns=existing, errors="ignore")


def temporal_train_val_test_split(
    df: pd.DataFrame,
    config: TemporalSplitConfig | None = None,
    target_col: str = "is_fraud",
) -> TemporalSplitResult:
    """Split transactions strictly by chronological step boundaries without random shuffling.

    Boundary steps are chosen on unique `step` values so transactions sharing the same
    step never straddle two splits (preventing same-step leakage across train/val/test).
    """
    cfg = config or TemporalSplitConfig()
    cfg.validate()

    if "step" not in df.columns:
        raise ValueError("Dataframe must contain 'step' column for temporal split.")
    if target_col not in df.columns:
        raise ValueError(f"Dataframe must contain target column '{target_col}'.")

    ordered = df.sort_values(
        by=["step", "event_order"] if "event_order" in df.columns else ["step"],
        kind="mergesort",
    ).reset_index(drop=True)

    step_counts = ordered.groupby("step", sort=True).size()
    if len(step_counts) < 3:
        raise ValueError("Need at least 3 distinct steps to create train/val/test temporal splits.")

    cum_ratios = step_counts.cumsum() / len(ordered)
    steps = step_counts.index.to_numpy()

    train_idx = int(np.searchsorted(cum_ratios.to_numpy(), cfg.train_ratio, side="left"))
    train_idx = max(0, min(train_idx, len(steps) - 3))
    val_idx = int(
        np.searchsorted(cum_ratios.to_numpy(), cfg.train_ratio + cfg.val_ratio, side="left")
    )
    val_idx = max(train_idx + 1, min(val_idx, len(steps) - 2))

    train_end_step = int(steps[train_idx])
    val_end_step = int(steps[val_idx])

    train_df = ordered[ordered["step"] <= train_end_step].copy().reset_index(drop=True)
    val_df = (
        ordered[(ordered["step"] > train_end_step) & (ordered["step"] <= val_end_step)]
        .copy()
        .reset_index(drop=True)
    )
    test_df = ordered[ordered["step"] > val_end_step].copy().reset_index(drop=True)

    summaries: dict[str, SplitSummary] = {}
    for split_name, split_df in (("train", train_df), ("val", val_df), ("test", test_df)):
        if split_df.empty:
            raise ValueError(f"Temporal split '{split_name}' is empty.")
        fraud_cnt = int(split_df[target_col].sum())
        if fraud_cnt < cfg.min_positive_per_split:
            raise ValueError(
                f"Temporal split '{split_name}' has only {fraud_cnt} positive cases "
                f"(minimum required: {cfg.min_positive_per_split}). Adjust split ratios."
            )
        summaries[split_name] = SplitSummary(
            name=split_name,
            row_count=int(len(split_df)),
            min_step=int(split_df["step"].min()),
            max_step=int(split_df["step"].max()),
            fraud_count=fraud_cnt,
            fraud_rate=float(split_df[target_col].mean()),
        )

    assert int(train_df["step"].max()) < int(val_df["step"].min())
    assert int(val_df["step"].max()) < int(test_df["step"].min())

    return TemporalSplitResult(
        train_df=train_df,
        val_df=val_df,
        test_df=test_df,
        train_end_step=train_end_step,
        val_end_step=val_end_step,
        summaries=summaries,
    )
