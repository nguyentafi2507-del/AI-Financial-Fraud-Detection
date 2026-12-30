"""PaySim dataset loading, strict schema validation, and integrity auditing."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.common.config import ALLOWED_TRANSACTION_TYPES
from src.common.logging_config import get_logger

logger = get_logger(__name__)

REQUIRED_PAYSIM_COLUMNS: tuple[str, ...] = (
    "step",
    "type",
    "amount",
    "nameOrig",
    "oldbalanceOrg",
    "newbalanceOrig",
    "nameDest",
    "oldbalanceDest",
    "newbalanceDest",
    "isFraud",
    "isFlaggedFraud",
)

# Minimum canonical columns required for behavioral/inference operations (labels optional).
CANONICAL_TRANSACTION_COLUMNS: tuple[str, ...] = (
    "transaction_id",
    "step",
    "transaction_type",
    "amount",
    "account_id",
    "recipient_id",
)


class DataSchemaError(ValueError):
    """Raised when an input dataset fails required schema or quality checks."""


@dataclass(frozen=True)
class DatasetIntegrityReport:
    """Reproducible metadata snapshot for an ingested dataset."""

    source_path: str
    file_size_bytes: int
    sha256_prefix: str
    row_count: int
    column_count: int
    columns: list[str]
    missing_values: dict[str, int]
    duplicate_rows: int
    min_step: int | None
    max_step: int | None
    fraud_count: int | None
    fraud_rate: float | None
    transaction_type_counts: dict[str, int]
    unique_accounts: int
    unique_recipients: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_sha256_prefix(file_path: Path, length: int = 16) -> str:
    """Compute a short SHA-256 checksum for reproducibility logging."""
    hasher = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()[:length]


class PaySimDataLoader:
    """Loads and validates raw PaySim CSV files without modifying source files."""

    def __init__(self, strict_types: bool = True) -> None:
        self.strict_types = strict_types

    def validate_raw_dataframe(self, df: pd.DataFrame) -> None:
        """Validate required PaySim columns, dtypes, nulls, and value domains."""
        if df.empty:
            raise DataSchemaError("Input PaySim dataframe is empty.")

        missing_cols = [col for col in REQUIRED_PAYSIM_COLUMNS if col not in df.columns]
        if missing_cols:
            raise DataSchemaError(f"Missing required PaySim columns: {missing_cols}")

        critical_non_null = ["step", "type", "amount", "nameOrig", "nameDest", "isFraud"]
        null_counts = df[critical_non_null].isna().sum()
        bad_nulls = {col: int(cnt) for col, cnt in null_counts.items() if cnt > 0}
        if bad_nulls:
            raise DataSchemaError(f"Null values found in critical columns: {bad_nulls}")

        if not np.issubdtype(df["step"].dtype, np.integer):
            if not np.all(np.isfinite(pd.to_numeric(df["step"], errors="coerce"))):
                raise DataSchemaError("Column 'step' contains non-numeric or non-finite values.")

        if (df["step"] < 0).any():
            raise DataSchemaError("Column 'step' contains negative values.")

        amounts = pd.to_numeric(df["amount"], errors="coerce")
        if amounts.isna().any() or not np.all(np.isfinite(amounts)):
            raise DataSchemaError("Column 'amount' contains NaN or non-finite values.")
        if (amounts < 0).any():
            raise DataSchemaError("Column 'amount' contains negative values.")

        if self.strict_types:
            observed_types = set(df["type"].astype(str).unique())
            unknown_types = sorted(observed_types - set(ALLOWED_TRANSACTION_TYPES))
            if unknown_types:
                raise DataSchemaError(
                    f"Unsupported transaction types found: {unknown_types}. "
                    f"Allowed: {list(ALLOWED_TRANSACTION_TYPES)}"
                )

        unique_labels = set(df["isFraud"].unique())
        if not unique_labels.issubset({0, 1, False, True}):
            raise DataSchemaError(f"Column 'isFraud' must be binary, got {unique_labels}")

    def load_csv(
        self,
        csv_path: str | Path,
        nrows: int | None = None,
    ) -> tuple[pd.DataFrame, DatasetIntegrityReport]:
        """Load a raw PaySim CSV, validate schema, and build an integrity report."""
        path = Path(csv_path)
        if not path.exists():
            raise FileNotFoundError(
                f"PaySim CSV not found at '{path}'. See data/README.md for download instructions."
            )

        logger.info("Loading PaySim CSV", extra={"path": str(path), "nrows": nrows})
        df = pd.read_csv(path, nrows=nrows)
        self.validate_raw_dataframe(df)

        fraud_series = df["isFraud"].astype(int)
        report = DatasetIntegrityReport(
            source_path=path.name,
            file_size_bytes=path.stat().st_size,
            sha256_prefix=compute_sha256_prefix(path),
            row_count=int(len(df)),
            column_count=int(df.shape[1]),
            columns=list(df.columns),
            missing_values={col: int(cnt) for col, cnt in df.isna().sum().items()},
            duplicate_rows=int(df.duplicated().sum()),
            min_step=int(df["step"].min()),
            max_step=int(df["step"].max()),
            fraud_count=int(fraud_series.sum()),
            fraud_rate=float(fraud_series.mean()),
            transaction_type_counts={
                str(k): int(v) for k, v in df["type"].value_counts().to_dict().items()
            },
            unique_accounts=int(df["nameOrig"].nunique()),
            unique_recipients=int(df["nameDest"].nunique()),
        )
        logger.info(
            "Validated PaySim dataset",
            extra={
                "rows": report.row_count,
                "fraud_count": report.fraud_count,
                "fraud_rate": round(report.fraud_rate or 0.0, 6),
                "step_range": [report.min_step, report.max_step],
            },
        )
        return df, report
