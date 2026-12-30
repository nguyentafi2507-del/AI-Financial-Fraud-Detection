"""Container entrypoint that initializes DB, ensures demo seed/artifacts if enabled, and starts API."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT / "backend"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from sqlalchemy import func, select

from database.connection import DatabaseManager
from database.models import Account
from scripts.generate_synthetic_paysim import generate_synthetic_paysim
from scripts.seed_demo_db import seed_database
from scripts.train_baseline import run_training_pipeline
from src.common.config import get_settings
from src.common.logging_config import configure_logging, get_logger

logger = get_logger("docker_entrypoint")


def wait_for_db(db: DatabaseManager, retries: int = 20, delay_sec: float = 1.5) -> None:
    for attempt in range(1, retries + 1):
        if db.ping():
            logger.info("Database connection ready", extra={"attempt": attempt})
            return
        logger.warning(
            "Waiting for database...",
            extra={"attempt": attempt, "max_retries": retries},
        )
        time.sleep(delay_sec)
    raise RuntimeError("Database did not become ready in time.")


def bootstrap_environment() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    auto_bootstrap = os.getenv("AUTO_BOOTSTRAP_DEMO", "true").strip().lower() in {
        "1",
        "true",
        "yes",
    }

    db = DatabaseManager(settings.database_url)
    wait_for_db(db)
    db.init_db()

    smoke_csv = settings.processed_data_dir / "synthetic_paysim_smoke.csv"
    raw_csv = settings.raw_data_dir / "paysim.csv"
    xgb_artifact = settings.ml_artifact_dir / "xgb_model.joblib"
    gru_artifact = settings.dl_artifact_dir / "gru_weights.pt"

    if auto_bootstrap and (not xgb_artifact.exists() or not gru_artifact.exists()):
        if not smoke_csv.exists():
            logger.info("Generating synthetic PaySim-schema smoke CSV for first-time Docker boot")
            smoke_csv.parent.mkdir(parents=True, exist_ok=True)
            df = generate_synthetic_paysim(n_accounts=160, seed=42)
            df.to_csv(smoke_csv, index=False)

        logger.info("Training initial baseline smoke artifacts for Docker startup")
        run_training_pipeline(
            input_csv=smoke_csv,
            artifact_dir=settings.model_artifact_dir,
            report_path=None,
            dataset_label="docker_synthetic_smoke",
            gru_epochs=10,
            xgb_estimators=100,
        )

    with db.session_factory() as session:
        account_count = int(session.scalar(select(func.count(Account.account_id))) or 0)

    if auto_bootstrap and account_count == 0:
        custom_seed = os.getenv("SEED_SOURCE_CSV", "").strip()
        if custom_seed:
            seed_source = Path(custom_seed)
        else:
            # Prefer multi-transaction demo history for rich mobile UI profiles and fast startup
            seed_source = smoke_csv
        if not seed_source.exists():
            smoke_csv.parent.mkdir(parents=True, exist_ok=True)
            df = generate_synthetic_paysim(n_accounts=160, seed=42)
            df.to_csv(smoke_csv, index=False)
            seed_source = smoke_csv

        logger.info(
            "Seeding empty database with synthetic demo accounts",
            extra={"source": seed_source.name},
        )
        n_accts, n_txns = seed_database(
            csv_path=seed_source,
            database_url=settings.database_url,
            max_accounts=15,
            nrows=200_000 if seed_source == raw_csv else None,
        )
        logger.info(
            "Seeded demo database successfully",
            extra={"accounts": n_accts, "transactions": n_txns},
        )
    else:
        logger.info(
            "Skipping demo seed (accounts already populated or auto-bootstrap disabled)",
            extra={"existing_accounts": account_count},
        )

    db.dispose()


def main() -> None:
    bootstrap_environment()
    host = os.getenv("APP_HOST", "0.0.0.0")
    port = os.getenv("APP_PORT", "8000")
    os.execvp(
        sys.executable,
        [sys.executable, "-m", "uvicorn", "api.main:app", "--host", host, "--port", port],
    )


if __name__ == "__main__":
    main()
