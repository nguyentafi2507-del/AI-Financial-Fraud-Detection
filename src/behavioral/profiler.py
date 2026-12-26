"""Account behavioral baseline profile built strictly from prior history."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd

from src.common.config import FEATURE_SCHEMA_VERSION


@dataclass(frozen=True)
class AccountProfile:
    """Point-in-time behavioral summary for a single synthetic account."""

    account_id: str
    as_of_step: int | None
    history_count: int
    insufficient_history: bool
    avg_amount: float
    std_amount: float
    median_amount: float
    p90_amount: float
    max_amount: float
    avg_amount_log: float
    median_amount_log: float
    iqr_amount_log: float
    transaction_type_distribution: dict[str, float]
    unique_recipients_count: int
    top_recipients: list[dict[str, Any]]
    avg_time_gap: float | None
    last_observed_step: int | None
    recent_txn_count_24h: int
    recent_total_amount_24h: float
    feature_version: str = FEATURE_SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class AccountProfiler:
    """Builds point-in-time account behavioral profiles with strict cold-start handling."""

    def __init__(self, min_history_for_baseline: int = 3) -> None:
        if min_history_for_baseline < 1:
            raise ValueError("min_history_for_baseline must be >= 1.")
        self.min_history_for_baseline = min_history_for_baseline

    def build_profile(
        self,
        account_id: str,
        history_df: pd.DataFrame | None,
        as_of_step: int | None = None,
    ) -> AccountProfile:
        """Compute baseline behavioral profile using ONLY transactions up to `as_of_step`."""
        if history_df is None or history_df.empty:
            return self._empty_profile(account_id=account_id, as_of_step=as_of_step)

        acct_col = "account_id" if "account_id" in history_df.columns else "nameOrig"
        recip_col = "recipient_id" if "recipient_id" in history_df.columns else "nameDest"
        type_col = "transaction_type" if "transaction_type" in history_df.columns else "type"

        scoped = history_df[history_df[acct_col].astype(str) == str(account_id)].copy()
        if as_of_step is not None:
            scoped = scoped[scoped["step"].astype(int) <= int(as_of_step)]

        if scoped.empty:
            return self._empty_profile(account_id=account_id, as_of_step=as_of_step)

        sort_cols = ["step", "event_order"] if "event_order" in scoped.columns else ["step"]
        scoped = scoped.sort_values(by=sort_cols, kind="mergesort")

        amounts = scoped["amount"].astype(float).to_numpy()
        amounts_log = np.log1p(np.maximum(amounts, 0.0))
        steps = scoped["step"].astype(int).to_numpy()
        history_count = int(len(scoped))
        last_step = int(steps[-1])
        reference_step = int(as_of_step) if as_of_step is not None else last_step

        type_counts = scoped[type_col].astype(str).str.upper().value_counts()
        type_dist = {
            str(tx_type): round(float(cnt / history_count), 4)
            for tx_type, cnt in type_counts.items()
        }

        recip_counts = scoped[recip_col].astype(str).value_counts()
        top_recipients = [
            {"recipient_id": str(rec), "count": int(cnt)}
            for rec, cnt in recip_counts.head(5).items()
        ]

        avg_time_gap: float | None = None
        if history_count >= 2:
            diffs = np.diff(steps)
            avg_time_gap = float(np.mean(diffs))

        recent_mask = (reference_step - steps) <= 24
        recent_mask &= (reference_step - steps) >= 0
        recent_txn_count_24h = int(np.sum(recent_mask))
        recent_total_amount_24h = float(np.sum(amounts[recent_mask]))

        q75, q25 = np.percentile(amounts_log, [75, 25])

        return AccountProfile(
            account_id=str(account_id),
            as_of_step=reference_step,
            history_count=history_count,
            insufficient_history=history_count < self.min_history_for_baseline,
            avg_amount=float(np.mean(amounts)),
            std_amount=float(np.std(amounts, ddof=0)),
            median_amount=float(np.median(amounts)),
            p90_amount=float(np.percentile(amounts, 90)),
            max_amount=float(np.max(amounts)),
            avg_amount_log=float(np.mean(amounts_log)),
            median_amount_log=float(np.median(amounts_log)),
            iqr_amount_log=float(q75 - q25),
            transaction_type_distribution=type_dist,
            unique_recipients_count=int(len(recip_counts)),
            top_recipients=top_recipients,
            avg_time_gap=avg_time_gap,
            last_observed_step=last_step,
            recent_txn_count_24h=recent_txn_count_24h,
            recent_total_amount_24h=recent_total_amount_24h,
        )

    def _empty_profile(self, account_id: str, as_of_step: int | None) -> AccountProfile:
        return AccountProfile(
            account_id=str(account_id),
            as_of_step=as_of_step,
            history_count=0,
            insufficient_history=True,
            avg_amount=0.0,
            std_amount=0.0,
            median_amount=0.0,
            p90_amount=0.0,
            max_amount=0.0,
            avg_amount_log=0.0,
            median_amount_log=0.0,
            iqr_amount_log=0.0,
            transaction_type_distribution={},
            unique_recipients_count=0,
            top_recipients=[],
            avg_time_gap=None,
            last_observed_step=None,
            recent_txn_count_24h=0,
            recent_total_amount_24h=0.0,
        )
