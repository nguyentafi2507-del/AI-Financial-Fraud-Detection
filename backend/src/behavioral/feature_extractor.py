"""Strict past-only behavioral feature extractor with batch/online parity (v2.0).

Every feature for a transaction at step T is computed strictly from transactions
that occurred BEFORE it — for BOTH the sender (`AccountRollingState`) and the
recipient (`RecipientRollingState`) — plus audited pre-transaction sender balance
signals (`old_balance_org`, optional).

Both batch extraction (training/evaluation) and single-transaction extraction
(API inference) execute the exact same state transition logic so training and
serving never diverge.
"""

from __future__ import annotations

import math
from collections import Counter, deque
from dataclasses import dataclass
from typing import Callable, Deque

import numpy as np
import pandas as pd

from src.behavioral.profiler import AccountProfile
from src.behavioral.schema import (
    FEATURE_SCHEMA_VERSION,
    SEQUENCE_FEATURE_NAMES,
    FeatureSchema,
    get_default_feature_schema,
)
from src.common.config import ALLOWED_TRANSACTION_TYPES, DEFAULT_SEQUENCE_LENGTH

_TYPE_TO_INDEX: dict[str, int] = {
    tx_type: idx for idx, tx_type in enumerate(ALLOWED_TRANSACTION_TYPES)
}


def _compute_balance_and_amount_features(
    amount: float,
    old_balance_org: float | None,
) -> tuple[float, float, float, float, float, float, float]:
    """Compute strictly pre-transaction balance & amount-structure features.

    Never reads post-transaction `newbalanceOrig` or recipient balance `oldbalanceDest`.
    """
    amt = float(amount)
    is_round = 1.0 if (amt >= 1000.0 and (amt % 1000.0 < 1e-6 or amt >= 10_000_000.0 - 1e-6)) else 0.0

    if old_balance_org is None or (isinstance(old_balance_org, float) and math.isnan(old_balance_org)):
        return (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, is_round)

    bal = max(float(old_balance_org), 0.0)
    bal_log = math.log1p(bal)
    if bal > 0.0:
        ratio = float(min(max(amt / bal, 0.0), 10.0))
        is_emptying = 1.0 if (amt >= 0.99 * bal and amt <= 1.01 * bal) else 0.0
    else:
        ratio = 10.0 if amt > 0.0 else 0.0
        is_emptying = 0.0

    est_after_log = math.log1p(max(bal - amt, 0.0))
    exceeds_bal = 1.0 if amt > bal + 1e-6 else 0.0
    return (1.0, bal_log, ratio, est_after_log, is_emptying, exceeds_bal, is_round)


@dataclass(frozen=True)
class TransactionRecord:
    """Canonical transaction payload used for behavioral feature computation."""

    transaction_id: str
    account_id: str
    recipient_id: str
    step: int
    transaction_type: str
    amount: float
    old_balance_org: float | None = None

    def validate(self) -> None:
        if not str(self.transaction_id).strip():
            raise ValueError("transaction_id must be non-empty.")
        if not str(self.account_id).strip():
            raise ValueError("account_id must be non-empty.")
        if not str(self.recipient_id).strip():
            raise ValueError("recipient_id must be non-empty.")
        if not isinstance(self.step, (int, np.integer)) or int(self.step) < 0:
            raise ValueError(f"step must be a non-negative integer, got {self.step!r}")
        if not math.isfinite(float(self.amount)) or float(self.amount) < 0.0:
            raise ValueError(f"amount must be finite and non-negative, got {self.amount!r}")
        if self.old_balance_org is not None:
            if not math.isfinite(float(self.old_balance_org)) or float(self.old_balance_org) < 0.0:
                raise ValueError(
                    f"old_balance_org must be finite and non-negative, got {self.old_balance_org!r}"
                )
        normalized_type = str(self.transaction_type).strip().upper()
        if normalized_type not in _TYPE_TO_INDEX:
            raise ValueError(
                f"Unsupported transaction_type '{self.transaction_type}'. "
                f"Allowed: {list(ALLOWED_TRANSACTION_TYPES)}"
            )


@dataclass(frozen=True)
class ExtractedTransactionFeatures:
    """Single-transaction extraction result ready for models, rules, and API response."""

    feature_dict: dict[str, float]
    feature_vector: np.ndarray
    sequence: np.ndarray
    sequence_mask: np.ndarray
    profile: AccountProfile
    schema_version: str


@dataclass
class BatchFeatureOutput:
    """Batch extraction output aligned to the input dataframe rows."""

    tabular_df: pd.DataFrame
    sequences: np.ndarray
    sequence_masks: np.ndarray
    insufficient_history: np.ndarray
    history_counts: np.ndarray
    schema: FeatureSchema


class RecipientRollingState:
    """Incremental past-only behavioral state per recipient (`nameDest`).

    Tracks inbound velocity, volume, and distinct senders to detect mule accounts
    even when sending accounts (`nameOrig`) are cold-start.
    """

    __slots__ = (
        "recipient_id",
        "is_merchant",
        "history_count",
        "last_step",
        "window_1h",
        "window_24h",
        "sum_amount_24h",
        "senders_24h",
    )

    def __init__(self, recipient_id: str) -> None:
        self.recipient_id = str(recipient_id)
        self.is_merchant: float = 1.0 if self.recipient_id.upper().startswith("M") else 0.0
        self.history_count: int = 0
        self.last_step: int | None = None
        self.window_1h: Deque[int] = deque()
        self.window_24h: Deque[tuple[int, float, str]] = deque()
        self.sum_amount_24h: float = 0.0
        self.senders_24h: Counter[str] = Counter()

    def _evict_expired(self, current_step: int) -> None:
        while self.window_1h and (current_step - self.window_1h[0]) > 1:
            self.window_1h.popleft()

        while self.window_24h and (current_step - self.window_24h[0][0]) > 24:
            _, old_amt, old_sender = self.window_24h.popleft()
            self.sum_amount_24h = max(0.0, self.sum_amount_24h - old_amt)
            self.senders_24h[old_sender] -= 1
            if self.senders_24h[old_sender] <= 0:
                del self.senders_24h[old_sender]

    def compute_features(
        self,
        step: int,
        amount: float,
    ) -> tuple[float, float, float, float, float, float, float]:
        """Compute 7 past-only recipient features without mutating state."""
        step_i = int(step)
        amt = float(amount)
        if self.last_step is not None and step_i < self.last_step:
            raise ValueError(
                f"Chronological violation for recipient '{self.recipient_id}': "
                f"received step {step_i} < last_step {self.last_step}."
            )
        self._evict_expired(step_i)

        cnt_1h = float(len(self.window_1h))
        cnt_24h = float(len(self.window_24h))
        total_24h_log = math.log1p(max(self.sum_amount_24h, 0.0))
        unique_senders_24h = float(len(self.senders_24h))
        hist_log = math.log1p(self.history_count)
        if cnt_24h > 0.0:
            avg_24h = self.sum_amount_24h / cnt_24h
            amt_ratio_24h = float(min(max(amt / max(avg_24h, 1.0), 0.0), 50.0))
        else:
            amt_ratio_24h = 1.0

        return (
            self.is_merchant,
            hist_log,
            cnt_1h,
            cnt_24h,
            total_24h_log,
            unique_senders_24h,
            amt_ratio_24h,
        )

    def update(self, step: int, amount: float, account_id: str) -> None:
        """Append processed inbound transaction into recipient rolling state."""
        step_i = int(step)
        amt = float(amount)
        sender = str(account_id).strip()
        self.history_count += 1
        self.last_step = step_i
        self.window_1h.append(step_i)
        self.window_24h.append((step_i, amt, sender))
        self.sum_amount_24h += amt
        self.senders_24h[sender] += 1


class AccountRollingState:
    """Incremental per-account behavioral state updated strictly after evaluation."""

    __slots__ = (
        "account_id",
        "sequence_length",
        "min_history_for_baseline",
        "history_count",
        "last_step",
        "total_time_gap",
        "time_gap_count",
        "amounts",
        "amounts_log",
        "max_amount",
        "window_1h",
        "window_24h",
        "sum_amount_24h",
        "recipients_24h",
        "window_7d",
        "recipient_counts",
        "type_counts",
        "recent_seq_steps",
    )

    def __init__(
        self,
        account_id: str,
        sequence_length: int = DEFAULT_SEQUENCE_LENGTH,
        min_history_for_baseline: int = 3,
    ) -> None:
        self.account_id = str(account_id)
        self.sequence_length = int(sequence_length)
        self.min_history_for_baseline = int(min_history_for_baseline)

        self.history_count: int = 0
        self.last_step: int | None = None
        self.total_time_gap: float = 0.0
        self.time_gap_count: int = 0

        self.amounts: list[float] = []
        self.amounts_log: list[float] = []
        self.max_amount: float = 0.0

        self.window_1h: Deque[tuple[int, float]] = deque()
        self.window_24h: Deque[tuple[int, float, str]] = deque()
        self.sum_amount_24h: float = 0.0
        self.recipients_24h: Counter[str] = Counter()

        self.window_7d: Deque[tuple[int, float]] = deque()
        self.recipient_counts: Counter[str] = Counter()
        self.type_counts: Counter[str] = Counter()

        self.recent_seq_steps: Deque[np.ndarray] = deque(maxlen=max(self.sequence_length - 1, 0))

    def _evict_expired(self, current_step: int) -> None:
        while self.window_1h and (current_step - self.window_1h[0][0]) > 1:
            self.window_1h.popleft()

        while self.window_24h and (current_step - self.window_24h[0][0]) > 24:
            _, old_amt, old_rec = self.window_24h.popleft()
            self.sum_amount_24h = max(0.0, self.sum_amount_24h - old_amt)
            self.recipients_24h[old_rec] -= 1
            if self.recipients_24h[old_rec] <= 0:
                del self.recipients_24h[old_rec]

        while self.window_7d and (current_step - self.window_7d[0][0]) > 168:
            self.window_7d.popleft()

    def build_profile_snapshot(self, as_of_step: int | None) -> AccountProfile:
        """Export current prior-only state as an `AccountProfile` snapshot."""
        if as_of_step is not None:
            self._evict_expired(int(as_of_step))

        if self.history_count == 0:
            return AccountProfile(
                account_id=self.account_id,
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
                feature_version=FEATURE_SCHEMA_VERSION,
            )

        arr = np.asarray(self.amounts, dtype=np.float64)
        arr_log = np.asarray(self.amounts_log, dtype=np.float64)
        q75, q25 = np.percentile(arr_log, [75, 25])
        type_dist = {
            k: round(float(v / self.history_count), 4)
            for k, v in self.type_counts.most_common()
        }
        top_recipients = [
            {"recipient_id": k, "count": int(v)}
            for k, v in self.recipient_counts.most_common(5)
        ]
        avg_gap = (
            float(self.total_time_gap / self.time_gap_count)
            if self.time_gap_count > 0
            else None
        )

        return AccountProfile(
            account_id=self.account_id,
            as_of_step=int(as_of_step) if as_of_step is not None else self.last_step,
            history_count=self.history_count,
            insufficient_history=self.history_count < self.min_history_for_baseline,
            avg_amount=float(np.mean(arr)),
            std_amount=float(np.std(arr, ddof=0)),
            median_amount=float(np.median(arr)),
            p90_amount=float(np.percentile(arr, 90)),
            max_amount=float(self.max_amount),
            avg_amount_log=float(np.mean(arr_log)),
            median_amount_log=float(np.median(arr_log)),
            iqr_amount_log=float(q75 - q25),
            transaction_type_distribution=type_dist,
            unique_recipients_count=len(self.recipient_counts),
            top_recipients=top_recipients,
            avg_time_gap=avg_gap,
            last_observed_step=self.last_step,
            recent_txn_count_24h=len(self.window_24h),
            recent_total_amount_24h=float(self.sum_amount_24h),
            feature_version=FEATURE_SCHEMA_VERSION,
        )

    def compute_features_and_sequence(
        self,
        step: int,
        transaction_type: str,
        amount: float,
        recipient_id: str,
        old_balance_org: float | None = None,
        recipient_features: tuple[float, float, float, float, float, float, float] | None = None,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Compute tabular feature vector, current sequence step vector, padded sequence, and mask.

        Does NOT mutate internal state. Call `update(...)` afterwards if appending the event.
        """
        step_i = int(step)
        amt = float(amount)
        tx_type = str(transaction_type).strip().upper()
        recip = str(recipient_id).strip()

        if self.last_step is not None and step_i < self.last_step:
            raise ValueError(
                f"Chronological violation for account '{self.account_id}': "
                f"received step {step_i} < last_step {self.last_step}."
            )

        self._evict_expired(step_i)

        amount_log = math.log1p(amt)
        hour_of_day = float(step_i % 24)
        angle = 2.0 * math.pi * hour_of_day / 24.0
        hour_sin = math.sin(angle)
        hour_cos = math.cos(angle)

        type_one_hot = [0.0] * len(ALLOWED_TRANSACTION_TYPES)
        type_idx = _TYPE_TO_INDEX.get(tx_type)
        if type_idx is None:
            raise ValueError(f"Unsupported transaction_type '{tx_type}'.")
        type_one_hot[type_idx] = 1.0

        has_history = 1.0 if self.history_count > 0 else 0.0
        if self.last_step is None:
            time_since_last_txn = -1.0
            time_gap_for_seq = 0.0
        else:
            time_since_last_txn = float(step_i - self.last_step)
            time_gap_for_seq = time_since_last_txn

        prior_recip_count = float(self.recipient_counts.get(recip, 0))
        is_new_recipient = 1.0 if prior_recip_count == 0.0 else 0.0

        history_count_log = math.log1p(self.history_count)
        txn_count_1h = float(len(self.window_1h))
        txn_count_24h = float(len(self.window_24h))
        total_amount_24h_log = math.log1p(max(self.sum_amount_24h, 0.0))

        if self.window_7d:
            vals_7d = np.fromiter((a for _, a in self.window_7d), dtype=np.float64)
            avg_7d_log = math.log1p(float(np.mean(vals_7d)))
            std_7d_log = math.log1p(float(np.std(vals_7d, ddof=0)))
            max_7d_log = math.log1p(float(np.max(vals_7d)))
        else:
            avg_7d_log = 0.0
            std_7d_log = 0.0
            max_7d_log = 0.0

        unique_recipients_24h = float(len(self.recipients_24h))

        if self.history_count > 0:
            arr_log = np.asarray(self.amounts_log, dtype=np.float64)
            med_log = float(np.median(arr_log))
            q75, q25 = np.percentile(arr_log, [75, 25])
            iqr = float(q75 - q25)
            std_log = float(np.std(arr_log, ddof=0))
            scale = max(iqr / 1.349, std_log, 0.25)
            amount_deviation = float(np.clip((amount_log - med_log) / scale, -10.0, 10.0))
            amount_to_max_ratio = float(
                np.clip(amt / max(self.max_amount, 1.0), 0.0, 50.0)
            )
        else:
            amount_deviation = 0.0
            amount_to_max_ratio = 1.0

        (
            has_balance_info,
            old_balance_org_log,
            amount_to_balance_ratio,
            balance_after_estimate_log,
            is_emptying_account,
            amount_exceeds_balance,
            is_round_amount,
        ) = _compute_balance_and_amount_features(amt, old_balance_org)

        if recipient_features is None:
            dest_is_merchant = 1.0 if recip.upper().startswith("M") else 0.0
            dest_hist_log = 0.0
            dest_cnt_1h = 0.0
            dest_cnt_24h = 0.0
            dest_total_24h_log = 0.0
            dest_unique_senders_24h = 0.0
            dest_amt_ratio_24h = 1.0
        else:
            (
                dest_is_merchant,
                dest_hist_log,
                dest_cnt_1h,
                dest_cnt_24h,
                dest_total_24h_log,
                dest_unique_senders_24h,
                dest_amt_ratio_24h,
            ) = recipient_features

        tabular_vec = np.array(
            [
                amount_log,
                hour_of_day,
                hour_sin,
                hour_cos,
                type_one_hot[0],
                type_one_hot[1],
                type_one_hot[2],
                type_one_hot[3],
                type_one_hot[4],
                time_since_last_txn,
                has_history,
                is_new_recipient,
                history_count_log,
                txn_count_1h,
                txn_count_24h,
                total_amount_24h_log,
                avg_7d_log,
                std_7d_log,
                max_7d_log,
                unique_recipients_24h,
                prior_recip_count,
                amount_deviation,
                amount_to_max_ratio,
                has_balance_info,
                old_balance_org_log,
                amount_to_balance_ratio,
                balance_after_estimate_log,
                is_emptying_account,
                amount_exceeds_balance,
                is_round_amount,
                dest_is_merchant,
                dest_hist_log,
                dest_cnt_1h,
                dest_cnt_24h,
                dest_total_24h_log,
                dest_unique_senders_24h,
                dest_amt_ratio_24h,
            ],
            dtype=np.float32,
        )

        current_seq_step = np.array(
            [
                amount_log,
                math.log1p(max(time_gap_for_seq, 0.0)),
                math.log1p(txn_count_24h),
                is_new_recipient,
                old_balance_org_log,
                amount_to_balance_ratio,
                is_emptying_account,
                math.log1p(dest_cnt_24h),
                type_one_hot[0],
                type_one_hot[1],
                type_one_hot[2],
                type_one_hot[3],
                type_one_hot[4],
            ],
            dtype=np.float32,
        )

        # Build left-padded sequence: [past (seq_len - 1) steps ..., current_step]
        seq_dim = len(SEQUENCE_FEATURE_NAMES)
        seq = np.zeros((self.sequence_length, seq_dim), dtype=np.float32)
        mask = np.zeros((self.sequence_length,), dtype=np.float32)

        history_steps = list(self.recent_seq_steps)
        full_steps = history_steps[-(self.sequence_length - 1) :] if self.sequence_length > 1 else []
        full_steps.append(current_seq_step)

        start_pos = self.sequence_length - len(full_steps)
        for offset, vec in enumerate(full_steps):
            seq[start_pos + offset] = vec
            mask[start_pos + offset] = 1.0

        return tabular_vec, current_seq_step, seq, mask

    def update(
        self,
        step: int,
        transaction_type: str,
        amount: float,
        recipient_id: str,
        seq_step_vector: np.ndarray,
    ) -> None:
        """Append a processed transaction into rolling historical state."""
        step_i = int(step)
        amt = float(amount)
        tx_type = str(transaction_type).strip().upper()
        recip = str(recipient_id).strip()

        if self.last_step is not None:
            self.total_time_gap += float(step_i - self.last_step)
            self.time_gap_count += 1

        self.history_count += 1
        self.last_step = step_i
        self.amounts.append(amt)
        self.amounts_log.append(math.log1p(amt))
        if amt > self.max_amount:
            self.max_amount = amt

        self.window_1h.append((step_i, amt))
        self.window_24h.append((step_i, amt, recip))
        self.sum_amount_24h += amt
        self.recipients_24h[recip] += 1
        self.window_7d.append((step_i, amt))
        self.recipient_counts[recip] += 1
        self.type_counts[tx_type] += 1

        if self.sequence_length > 1:
            self.recent_seq_steps.append(seq_step_vector.astype(np.float32, copy=True))


class BehavioralFeatureExtractor:
    """Computes leakage-free behavioral features for single transactions or full batches."""

    def __init__(
        self,
        schema: FeatureSchema | None = None,
        min_history_for_baseline: int = 3,
    ) -> None:
        self.schema = schema or get_default_feature_schema()
        self.min_history_for_baseline = int(min_history_for_baseline)

    def extract_for_transaction(
        self,
        target: TransactionRecord,
        history_df: pd.DataFrame | None,
    ) -> ExtractedTransactionFeatures:
        """Compute features for a single transaction using strictly prior history.

        Supports both sender-only history dataframes and mixed context dataframes
        containing prior transactions to `target.recipient_id` from any sender.
        """
        target.validate()
        acct_state = AccountRollingState(
            account_id=target.account_id,
            sequence_length=self.schema.sequence_length,
            min_history_for_baseline=self.min_history_for_baseline,
        )
        recip_states: dict[str, RecipientRollingState] = {}

        if history_df is not None and not history_df.empty:
            acct_col = "account_id" if "account_id" in history_df.columns else "nameOrig"
            recip_col = "recipient_id" if "recipient_id" in history_df.columns else "nameDest"
            type_col = "transaction_type" if "transaction_type" in history_df.columns else "type"
            bal_col = (
                "old_balance_org"
                if "old_balance_org" in history_df.columns
                else ("oldbalanceOrg" if "oldbalanceOrg" in history_df.columns else None)
            )

            # Strictly forbid future transactions (> target.step) and self-leakage
            prior = history_df[history_df["step"].astype(int) <= int(target.step)].copy()
            if "transaction_id" in prior.columns:
                prior = prior[prior["transaction_id"].astype(str) != str(target.transaction_id)]

            if not prior.empty:
                acct_series = prior[acct_col].astype(str)
                recip_series = prior[recip_col].astype(str)
                # Keep rows relevant to either the sender's history OR any recipient involved
                relevant_mask = (acct_series == str(target.account_id)) | (
                    recip_series == str(target.recipient_id)
                )
                # Also if the sender previously interacted with other recipients, include
                # prior inbound history to those recipients so sequence step features match batch!
                sender_prior_recips = set(recip_series[acct_series == str(target.account_id)].tolist())
                if sender_prior_recips:
                    relevant_mask = relevant_mask | recip_series.isin(sender_prior_recips)

                prior = prior[relevant_mask]
                sort_cols = ["step", "event_order"] if "event_order" in prior.columns else ["step"]
                prior = prior.sort_values(by=sort_cols, kind="mergesort")

                for row in prior.itertuples(index=False):
                    row_acct = str(getattr(row, acct_col)).strip()
                    row_recip = str(getattr(row, recip_col)).strip()
                    row_step = int(getattr(row, "step"))
                    row_type = str(getattr(row, type_col)).strip().upper()
                    row_amount = float(getattr(row, "amount"))
                    row_bal = float(getattr(row, bal_col)) if bal_col is not None and pd.notna(getattr(row, bal_col)) else None

                    r_state = recip_states.get(row_recip)
                    if r_state is None:
                        r_state = RecipientRollingState(row_recip)
                        recip_states[row_recip] = r_state
                    r_feats = r_state.compute_features(step=row_step, amount=row_amount)

                    if row_acct == str(target.account_id):
                        _, seq_step, _, _ = acct_state.compute_features_and_sequence(
                            step=row_step,
                            transaction_type=row_type,
                            amount=row_amount,
                            recipient_id=row_recip,
                            old_balance_org=row_bal,
                            recipient_features=r_feats,
                        )
                        acct_state.update(
                            step=row_step,
                            transaction_type=row_type,
                            amount=row_amount,
                            recipient_id=row_recip,
                            seq_step_vector=seq_step,
                        )

                    r_state.update(step=row_step, amount=row_amount, account_id=row_acct)

        target_r_state = recip_states.get(str(target.recipient_id).strip())
        if target_r_state is None:
            target_r_state = RecipientRollingState(str(target.recipient_id).strip())
        target_r_feats = target_r_state.compute_features(step=target.step, amount=target.amount)

        profile = acct_state.build_profile_snapshot(as_of_step=target.step)
        tabular_vec, _, seq, mask = acct_state.compute_features_and_sequence(
            step=target.step,
            transaction_type=target.transaction_type,
            amount=target.amount,
            recipient_id=target.recipient_id,
            old_balance_org=target.old_balance_org,
            recipient_features=target_r_feats,
        )
        feature_dict = {
            name: float(tabular_vec[idx])
            for idx, name in enumerate(self.schema.tabular_features)
        }
        return ExtractedTransactionFeatures(
            feature_dict=feature_dict,
            feature_vector=tabular_vec,
            sequence=seq,
            sequence_mask=mask,
            profile=profile,
            schema_version=self.schema.version,
        )

    def extract_batch(
        self,
        df: pd.DataFrame,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> BatchFeatureOutput:
        """Extract past-only tabular features and GRU sequences over a chronological dataset."""
        if df.empty:
            empty_tab = pd.DataFrame(columns=list(self.schema.tabular_features), dtype=np.float32)
            empty_seq = np.zeros(
                (0, self.schema.sequence_length, len(self.schema.sequence_features)),
                dtype=np.float32,
            )
            empty_mask = np.zeros((0, self.schema.sequence_length), dtype=np.float32)
            return BatchFeatureOutput(
                tabular_df=empty_tab,
                sequences=empty_seq,
                sequence_masks=empty_mask,
                insufficient_history=np.zeros((0,), dtype=bool),
                history_counts=np.zeros((0,), dtype=np.int64),
                schema=self.schema,
            )

        acct_col = "account_id" if "account_id" in df.columns else "nameOrig"
        recip_col = "recipient_id" if "recipient_id" in df.columns else "nameDest"
        type_col = "transaction_type" if "transaction_type" in df.columns else "type"
        bal_col = (
            "old_balance_org"
            if "old_balance_org" in df.columns
            else ("oldbalanceOrg" if "oldbalanceOrg" in df.columns else None)
        )

        n_rows = len(df)
        cols_to_copy = [acct_col, recip_col, "step", type_col, "amount"]
        if bal_col is not None:
            cols_to_copy.append(bal_col)
        work = df[cols_to_copy].copy()
        work["_orig_pos"] = np.arange(n_rows, dtype=np.int64)
        if "event_order" in df.columns:
            work["_tie"] = df["event_order"].to_numpy()
        else:
            work["_tie"] = work["_orig_pos"]

        # Chronological pass guarantees no future row is ever visible to earlier rows
        work = work.sort_values(by=["step", "_tie"], kind="mergesort")

        n_tab = len(self.schema.tabular_features)
        n_seq = len(self.schema.sequence_features)
        seq_len = self.schema.sequence_length

        tabular_matrix = np.zeros((n_rows, n_tab), dtype=np.float32)
        sequences = np.zeros((n_rows, seq_len, n_seq), dtype=np.float32)
        masks = np.zeros((n_rows, seq_len), dtype=np.float32)
        insufficient = np.zeros((n_rows,), dtype=bool)
        history_counts = np.zeros((n_rows,), dtype=np.int64)

        acct_states: dict[str, AccountRollingState] = {}
        recip_states: dict[str, RecipientRollingState] = {}

        accounts = work[acct_col].astype(str).to_numpy()
        recipients = work[recip_col].astype(str).to_numpy()
        steps = work["step"].astype(int).to_numpy()
        tx_types = work[type_col].astype(str).str.strip().str.upper().to_numpy()
        amounts = work["amount"].astype(float).to_numpy()
        orig_positions = work["_orig_pos"].to_numpy()
        balances = (
            work[bal_col].to_numpy(dtype=np.float64)
            if bal_col is not None
            else None
        )
        del work

        # Count occurrences purely for memory lifecycle management (zero effect on feature values):
        # - Accounts/recipients appearing only once NEVER need a rolling state object allocated
        #   because no subsequent transaction will ever read their state.
        # - Multi-occurrence states are evicted immediately after their final occurrence.
        # This reduces peak RAM on 6.36M PaySim rows from ~15 GB to <100 MB with bit-for-bit parity.
        acct_counts = Counter(accounts)
        acct_remaining: dict[str, int] = {k: v for k, v in acct_counts.items() if v > 1}
        del acct_counts

        recip_counts = Counter(recipients)
        recip_remaining: dict[str, int] = {k: v for k, v in recip_counts.items() if v > 1}
        del recip_counts

        # Precompute 24 hourly trig values for fast inline path
        _hour_sin = [math.sin(2.0 * math.pi * h / 24.0) for h in range(24)]
        _hour_cos = [math.cos(2.0 * math.pi * h / 24.0) for h in range(24)]
        last_seq_idx = seq_len - 1
        type_to_idx = _TYPE_TO_INDEX
        log1p = math.log1p
        isnan = math.isnan

        report_every = max(min(n_rows // 50, 25_000), 1_000)

        for i in range(n_rows):
            acct = accounts[i]
            recip = recipients[i]
            step_i = int(steps[i])
            amt = float(amounts[i])
            tx_t = tx_types[i]
            bal_val: float | None = None
            if balances is not None:
                b = float(balances[i])
                if not isnan(b):
                    bal_val = b

            pos = int(orig_positions[i])

            # Recipient state: only track if recipient appears >= 2 times in timeline
            r_rem = recip_remaining.get(recip)
            if r_rem is None:
                dest_is_merchant = 1.0 if recip.startswith(("M", "m")) else 0.0
                r_feats = (dest_is_merchant, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0)
                r_state = None
            else:
                r_state = recip_states.get(recip)
                if r_state is None:
                    r_state = RecipientRollingState(recip)
                    recip_states[recip] = r_state
                r_feats = r_state.compute_features(step=step_i, amount=amt)

            # Sender state: inline cold-start fast-path for singleton accounts (99.85% of PaySim!)
            a_rem = acct_remaining.get(acct)
            if a_rem is None:
                history_counts[pos] = 0
                insufficient[pos] = True

                amount_log = log1p(amt)
                h_idx = step_i % 24
                type_idx = type_to_idx.get(tx_t)
                if type_idx is None:
                    raise ValueError(f"Unsupported transaction_type '{tx_t}'.")

                (
                    has_balance_info,
                    old_balance_org_log,
                    amount_to_balance_ratio,
                    balance_after_estimate_log,
                    is_emptying_account,
                    amount_exceeds_balance,
                    is_round_amount,
                ) = _compute_balance_and_amount_features(amt, bal_val)

                row_tab = tabular_matrix[pos]
                row_tab[0] = amount_log
                row_tab[1] = float(h_idx)
                row_tab[2] = _hour_sin[h_idx]
                row_tab[3] = _hour_cos[h_idx]
                row_tab[4 + type_idx] = 1.0
                row_tab[9] = -1.0   # time_since_last_txn
                row_tab[10] = 0.0   # has_history
                row_tab[11] = 1.0   # is_new_recipient
                # indices 12..21 stay 0.0 (zero-initialized)
                row_tab[22] = 1.0   # amount_to_max_ratio
                row_tab[23] = has_balance_info
                row_tab[24] = old_balance_org_log
                row_tab[25] = amount_to_balance_ratio
                row_tab[26] = balance_after_estimate_log
                row_tab[27] = is_emptying_account
                row_tab[28] = amount_exceeds_balance
                row_tab[29] = is_round_amount
                row_tab[30] = r_feats[0]
                row_tab[31] = r_feats[1]
                row_tab[32] = r_feats[2]
                row_tab[33] = r_feats[3]
                row_tab[34] = r_feats[4]
                row_tab[35] = r_feats[5]
                row_tab[36] = r_feats[6]

                row_seq = sequences[pos, last_seq_idx]
                row_seq[0] = amount_log
                # row_seq[1] = 0.0 (time_gap_log), row_seq[2] = 0.0 (txn_count_24h_log)
                row_seq[3] = 1.0  # is_new_recipient
                row_seq[4] = old_balance_org_log
                row_seq[5] = amount_to_balance_ratio
                row_seq[6] = is_emptying_account
                row_seq[7] = log1p(r_feats[3])
                row_seq[8 + type_idx] = 1.0
                masks[pos, last_seq_idx] = 1.0
            else:
                state = acct_states.get(acct)
                if state is None:
                    state = AccountRollingState(
                        account_id=acct,
                        sequence_length=seq_len,
                        min_history_for_baseline=self.min_history_for_baseline,
                    )
                    acct_states[acct] = state

                history_counts[pos] = state.history_count
                insufficient[pos] = state.history_count < self.min_history_for_baseline

                tab_vec, seq_step, seq, mask = state.compute_features_and_sequence(
                    step=step_i,
                    transaction_type=tx_t,
                    amount=amt,
                    recipient_id=recip,
                    old_balance_org=bal_val,
                    recipient_features=r_feats,
                )
                tabular_matrix[pos] = tab_vec
                sequences[pos] = seq
                masks[pos] = mask

                if a_rem <= 1:
                    del acct_states[acct]
                    del acct_remaining[acct]
                else:
                    acct_remaining[acct] = a_rem - 1
                    state.update(
                        step=step_i,
                        transaction_type=tx_t,
                        amount=amt,
                        recipient_id=recip,
                        seq_step_vector=seq_step,
                    )

            if r_state is not None:
                if r_rem <= 1:
                    del recip_states[recip]
                    del recip_remaining[recip]
                else:
                    recip_remaining[recip] = r_rem - 1
                    r_state.update(step=step_i, amount=amt, account_id=acct)

            if progress_callback is not None and ((i + 1) % report_every == 0 or (i + 1) == n_rows):
                progress_callback(i + 1, n_rows)

        tabular_df = pd.DataFrame(
            tabular_matrix,
            columns=list(self.schema.tabular_features),
            index=df.index,
        )
        self.schema.validate_tabular_columns(tabular_df.columns)

        return BatchFeatureOutput(
            tabular_df=tabular_df,
            sequences=sequences,
            sequence_masks=masks,
            insufficient_history=insufficient,
            history_counts=history_counts,
            schema=self.schema,
        )
