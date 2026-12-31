"""Versioned feature schema ensuring strict parity between training and inference."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Sequence

from src.common.config import (
    ALLOWED_TRANSACTION_TYPES,
    DEFAULT_SEQUENCE_LENGTH,
    FEATURE_SCHEMA_VERSION,
    PROHIBITED_INFERENCE_COLUMNS,
)

TABULAR_FEATURE_NAMES: tuple[str, ...] = (
    # Transaction-level features (9)
    "amount_log",
    "hour_of_day",
    "hour_sin",
    "hour_cos",
    "type_CASH_IN",
    "type_CASH_OUT",
    "type_DEBIT",
    "type_PAYMENT",
    "type_TRANSFER",
    # Sender past-only behavioral features (14)
    "time_since_last_txn",
    "has_history",
    "is_new_recipient",
    "history_count_log",
    "txn_count_1h",
    "txn_count_24h",
    "total_amount_24h_log",
    "avg_amount_7d_log",
    "std_amount_7d_log",
    "max_amount_7d_log",
    "unique_recipients_24h",
    "recipient_txn_count",
    "amount_deviation",
    "amount_to_max_ratio",
    # Pre-transaction sender balance & amount structure features (7)
    "has_balance_info",
    "old_balance_org_log",
    "amount_to_balance_ratio",
    "balance_after_estimate_log",
    "is_emptying_account",
    "amount_exceeds_balance",
    "is_round_amount",
    # Recipient past-only behavioral features (7)
    "dest_is_merchant",
    "dest_history_count_log",
    "dest_txn_count_1h",
    "dest_txn_count_24h",
    "dest_total_amount_24h_log",
    "dest_unique_senders_24h",
    "dest_amount_ratio_24h",
)

SEQUENCE_FEATURE_NAMES: tuple[str, ...] = (
    # Continuous / binary behavioral step features (indices 0..7)
    "amount_log",
    "time_gap_log",
    "txn_count_24h_log",
    "is_new_recipient",
    "old_balance_org_log",
    "amount_to_balance_ratio",
    "is_emptying_account",
    "dest_txn_count_24h_log",
    # One-hot transaction type features (indices 8..12)
    "type_CASH_IN",
    "type_CASH_OUT",
    "type_DEBIT",
    "type_PAYMENT",
    "type_TRANSFER",
)

CONTINUOUS_SEQUENCE_INDICES: tuple[int, ...] = (0, 1, 2, 3, 4, 5, 6, 7)
CATEGORICAL_SEQUENCE_INDICES: tuple[int, ...] = (8, 9, 10, 11, 12)


class FeatureSchemaMismatchError(ValueError):
    """Raised when inference feature schema does not match saved model artifacts."""


@dataclass(frozen=True)
class FeatureSchema:
    """Immutable specification of tabular and sequence features persisted with artifacts."""

    version: str = FEATURE_SCHEMA_VERSION
    tabular_features: tuple[str, ...] = TABULAR_FEATURE_NAMES
    sequence_features: tuple[str, ...] = SEQUENCE_FEATURE_NAMES
    sequence_length: int = DEFAULT_SEQUENCE_LENGTH
    allowed_transaction_types: tuple[str, ...] = ALLOWED_TRANSACTION_TYPES
    continuous_sequence_indices: tuple[int, ...] = CONTINUOUS_SEQUENCE_INDICES
    categorical_sequence_indices: tuple[int, ...] = CATEGORICAL_SEQUENCE_INDICES

    def validate_no_prohibited_columns(self, column_names: Sequence[str]) -> None:
        prohibited = set(PROHIBITED_INFERENCE_COLUMNS) | {"is_fraud", "is_fraud_label"}
        leaked = sorted(set(column_names) & prohibited)
        if leaked:
            raise FeatureSchemaMismatchError(
                f"Prohibited target/post-hoc leakage columns detected in feature matrix: {leaked}"
            )

    def validate_tabular_columns(self, column_names: Sequence[str]) -> None:
        self.validate_no_prohibited_columns(column_names)
        if tuple(column_names) != self.tabular_features:
            raise FeatureSchemaMismatchError(
                "Tabular feature columns or ordering mismatch. "
                f"Expected ({len(self.tabular_features)}): {list(self.tabular_features)}, "
                f"got ({len(column_names)}): {list(column_names)}"
            )

    def validate_sequence_shape(self, shape: tuple[int, ...]) -> None:
        if len(shape) != 3:
            raise FeatureSchemaMismatchError(
                f"Sequence tensor must be 3D (batch, seq_len, features), got shape {shape}"
            )
        _, seq_len, n_features = shape
        if seq_len != self.sequence_length or n_features != len(self.sequence_features):
            raise FeatureSchemaMismatchError(
                f"Sequence shape mismatch: expected (*, {self.sequence_length}, "
                f"{len(self.sequence_features)}), got {shape}"
            )

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        return {
            k: list(v) if isinstance(v, tuple) else v
            for k, v in raw.items()
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "FeatureSchema":
        return cls(
            version=str(payload["version"]),
            tabular_features=tuple(payload["tabular_features"]),
            sequence_features=tuple(payload["sequence_features"]),
            sequence_length=int(payload["sequence_length"]),
            allowed_transaction_types=tuple(payload["allowed_transaction_types"]),
            continuous_sequence_indices=tuple(payload["continuous_sequence_indices"]),
            categorical_sequence_indices=tuple(payload["categorical_sequence_indices"]),
        )


def get_default_feature_schema(sequence_length: int = DEFAULT_SEQUENCE_LENGTH) -> FeatureSchema:
    """Return the canonical v1.0.0 feature schema."""
    return FeatureSchema(sequence_length=sequence_length)
