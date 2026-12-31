"""Application settings and immutable domain constants."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Tuple

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]

ALLOWED_TRANSACTION_TYPES: Tuple[str, ...] = (
    "CASH_IN",
    "CASH_OUT",
    "DEBIT",
    "PAYMENT",
    "TRANSFER",
)

# Columns that MUST NEVER be used as model inference features due to target or post-hoc leakage.
PROHIBITED_INFERENCE_COLUMNS: Tuple[str, ...] = (
    "isFraud",
    "isFlaggedFraud",
    "newbalanceOrig",
    "newbalanceDest",
)

# External recipient pre-transaction balance remains excluded because the sending bank
# cannot observe an external recipient's balance prior to transaction settlement.
# Sender pre-transaction balance (`oldbalanceOrg` -> `old_balance_org`) is promoted to an
# audited pre-transaction signal in v2.0.0 (documented in reports/leakage_audit.md).
AUDITED_EXCLUDED_BALANCE_COLUMNS: Tuple[str, ...] = (
    "oldbalanceDest",
)

FEATURE_SCHEMA_VERSION: str = "2.0.0"
DEFAULT_SEQUENCE_LENGTH: int = 8
MODEL_BUNDLE_VERSION: str = "v2.0.0-enhanced"


def _resolve_path(raw_value: str, base_dir: Path) -> Path:
    path = Path(raw_value)
    return path if path.is_absolute() else (base_dir / path).resolve()


@dataclass(frozen=True)
class Settings:
    """Typed runtime configuration loaded from environment variables."""

    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    database_url: str = "sqlite:///./data/processed/fraud_detection.db"
    data_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data")
    model_artifact_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "artifacts")
    log_level: str = "INFO"
    api_base_url: str = "http://localhost:8000"
    feature_schema_version: str = FEATURE_SCHEMA_VERSION
    sequence_length: int = DEFAULT_SEQUENCE_LENGTH
    model_version: str = MODEL_BUNDLE_VERSION
    max_payload_bytes: int = 65_536

    @property
    def raw_data_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def processed_data_dir(self) -> Path:
        return self.data_dir / "processed"

    @property
    def ml_artifact_dir(self) -> Path:
        return self.model_artifact_dir / "ml"

    @property
    def dl_artifact_dir(self) -> Path:
        return self.model_artifact_dir / "dl"

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> "Settings":
        dotenv_path = env_file or (PROJECT_ROOT / ".env")
        if dotenv_path.exists():
            load_dotenv(dotenv_path=dotenv_path, override=False)

        data_dir = _resolve_path(os.getenv("DATA_DIR", "data"), PROJECT_ROOT)
        artifact_dir = _resolve_path(
            os.getenv("MODEL_ARTIFACT_DIR", "artifacts"), PROJECT_ROOT
        )
        default_sqlite = f"sqlite:///{(data_dir / 'processed' / 'fraud_detection.db').as_posix()}"

        return cls(
            app_env=os.getenv("APP_ENV", "development"),
            app_host=os.getenv("APP_HOST", "0.0.0.0"),
            app_port=int(os.getenv("APP_PORT", "8000")),
            database_url=os.getenv("DATABASE_URL", default_sqlite),
            data_dir=data_dir,
            model_artifact_dir=artifact_dir,
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            api_base_url=os.getenv("API_BASE_URL", "http://localhost:8000"),
            feature_schema_version=os.getenv(
                "FEATURE_SCHEMA_VERSION", FEATURE_SCHEMA_VERSION
            ),
            sequence_length=int(os.getenv("SEQUENCE_LENGTH", str(DEFAULT_SEQUENCE_LENGTH))),
            model_version=os.getenv("MODEL_VERSION", MODEL_BUNDLE_VERSION),
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings."""
    return Settings.from_env()
