"""Strict past-only behavioral feature extractor with batch/online parity.

Every feature for a transaction at step T is computed strictly from transactions
that occurred BEFORE it. Both batch extraction (training/evaluation) and single-
transaction extraction (API inference) execute the exact same `AccountRollingState`
transition logic so training and inference never diverge.
"""

from __future__ import annotations

import math
from collections import Counter, deque
from dataclasses import dataclass
from typing import Deque

import numpy as np
import pandas as pd

from src.behavioral.profiler import AccountProfile
from src.behavioral.schema import (
    FEATURE_SCHEMA_VERSION,
    SEQUENCE_FEATURE_NAMES,
    TABULAR_FEATURE_NAMES,
    FeatureSchema,
    get_default_feature_schema,
)
from src.common.config import ALLOWED_TRANSACTION_TYPES, DEFAULT_SEQUENCE_LENGTH

_TYPE_TO_INDEX: dict[str, int] = {
    tx_type: idx for idx, tx_type in enumerate(ALLOWED_TRANSACTION_TYPES)
}


@dataclass(frozen=True)
class TransactionRecord:
    """Canonical transaction payload used for behavioral feature computation."""

    transaction_id: str
    account_id: str
    recipient_id: str
    step: int
    transaction_type: str
    amount: float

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


class AccountRollingState:
    """Incremental per-account behavioral state updated strictly after evaluation."""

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
            ],
            dtype=np.float32,
        )

        current_seq_step = np.array(
            [
                amount_log,
                math.log1p(max(time_gap_for_seq, 0.0)),
                math.log1p(txn_count_24h),
                is_new_recipient,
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
        """Compute features for a single transaction using strictly prior history."""
        target.validate()
        state = AccountRollingState(
            account_id=target.account_id,
            sequence_length=self.schema.sequence_length,
            min_history_for_baseline=self.min_history_for_baseline,
        )

        if history_df is not None and not history_df.empty:
            acct_col = "account_id" if "account_id" in history_df.columns else "nameOrig"
            recip_col = "recipient_id" if "recipient_id" in history_df.columns else "nameDest"
            type_col = "transaction_type" if "transaction_type" in history_df.columns else "type"

            prior = history_df[history_df[acct_col].astype(str) == str(target.account_id)].copy()
            # Strictly forbid future transactions (> target.step)
            prior = prior[prior["step"].astype(int) <= int(target.step)]
            if "transaction_id" in prior.columns:
                prior = prior[prior["transaction_id"].astype(str) != str(target.transaction_id)]

            if not prior.empty:
                sort_cols = ["step", "event_order"] if "event_order" in prior.columns else ["step"]
                prior = prior.sort_values(by=sort_cols, kind="mergesort")
                for row in prior.itertuples(index=False):
                    row_step = int(getattr(row, "step"))
                    row_type = str(getattr(row, type_col)).strip().upper()
                    row_amount = float(getattr(row, "amount"))
                    row_recip = str(getattr(row, recip_col)).strip()
                    _, seq_step, _, _ = state.compute_features_and_sequence(
                        step=row_step,
                        transaction_type=row_type,
                        amount=row_amount,
                        recipient_id=row_recip,
                    )
                    state.update(
                        step=row_step,
                        transaction_type=row_type,
                        amount=row_amount,
                        recipient_id=row_recip,
                        seq_step_vector=seq_step,
                    )

        profile = state.build_profile_snapshot(as_of_step=target.step)
        tabular_vec, _, seq, mask = state.compute_features_and_sequence(
            step=target.step,
            transaction_type=target.transaction_type,
            amount=target.amount,
            recipient_id=target.recipient_id,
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

    def extract_batch(self, df: pd.DataFrame) -> BatchFeatureOutput:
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

        n_rows = len(df)
        work = df[[acct_col, recip_col, "step", type_col, "amount"]].copy()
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

        states: dict[str, AccountRollingState] = {}

        accounts = work[acct_col].astype(str).to_numpy()
        recipients = work[recip_col].astype(str).to_numpy()
        steps = work["step"].astype(int).to_numpy()
        tx_types = work[type_col].astype(str).str.strip().str.upper().to_numpy()
        amounts = work["amount"].astype(float).to_numpy()
        orig_positions = work["_orig_pos"].to_numpy()

        for i in range(n_rows):
            acct = accounts[i]
            state = states.get(acct)
            if state is None:
                state = AccountRollingState(
                    account_id=acct,
                    sequence_length=seq_len,
                    min_history_for_baseline=self.min_history_for_baseline,
                )
                states[acct] = state

            pos = int(orig_positions[i])
            history_counts[pos] = state.history_count
            insufficient[pos] = state.history_count < self.min_history_for_baseline

            tab_vec, seq_step, seq, mask = state.compute_features_and_sequence(
                step=int(steps[i]),
                transaction_type=tx_types[i],
                amount=float(amounts[i]),
                recipient_id=recipients[i],
            )
            tabular_matrix[pos] = tab_vec
            sequences[pos] = seq
            masks[pos] = mask

            state.update(
                step=int(steps[i]),
                transaction_type=tx_types[i],
                amount=float(amounts[i]),
                recipient_id=recipients[i],
                seq_step_vector=seq_step,
            )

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
