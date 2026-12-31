"""Shared pytest fixtures for unit, integration, and end-to-end tests."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from database.connection import DatabaseManager
from database.repositories.account_repository import AccountRepository
from scripts.generate_synthetic_paysim import generate_synthetic_paysim
from scripts.train_baseline import run_training_pipeline
from src.common.config import Settings
from src.models.inference import HybridModelService


@pytest.fixture(scope="session")
def synthetic_paysim_df() -> pd.DataFrame:
    """Small deterministic synthetic PaySim-schema dataframe shared across session tests."""
    return generate_synthetic_paysim(
        n_accounts=45,
        txns_per_account_range=(15, 25),
        max_step=180,
        fraud_rate_target=0.06,
        seed=123,
    )


@pytest.fixture(scope="session")
def trained_artifacts_dir(tmp_path_factory: pytest.TempPathFactory, synthetic_paysim_df: pd.DataFrame) -> Path:
    """Train lightweight baseline XGBoost + GRU artifacts once per pytest session."""
    base = tmp_path_factory.mktemp("baseline_artifacts")
    csv_path = base / "synthetic_smoke.csv"
    synthetic_paysim_df.to_csv(csv_path, index=False)

    artifact_dir = base / "artifacts"
    run_training_pipeline(
        input_csv=csv_path,
        artifact_dir=artifact_dir,
        report_path=base / "eval_report.md",
        dataset_label="pytest_synthetic_smoke",
        gru_epochs=3,
        xgb_estimators=25,
        show_progress=False,
    )
    return artifact_dir


@pytest.fixture()
def test_db_manager(tmp_path: Path) -> DatabaseManager:
    """Isolated per-test SQLite database with schema initialized."""
    db_file = tmp_path / "test_fraud.db"
    mgr = DatabaseManager(f"sqlite:///{db_file.as_posix()}")
    mgr.init_db()
    yield mgr
    mgr.dispose()


@pytest.fixture()
def seeded_db_manager(test_db_manager: DatabaseManager) -> DatabaseManager:
    """Test DB pre-seeded with one established account and one cold-start account."""
    with test_db_manager.session_factory() as session:
        repo = AccountRepository(session)
        repo.upsert_account("ACC_ESTABLISHED", metadata={"synthetic": True})
        repo.upsert_account("ACC_COLDSTART", metadata={"synthetic": True})
        session.flush()

        history = [
            ("tx-h-1", "REC_KNOWN_1", 10, "PAYMENT", 500.0),
            ("tx-h-2", "REC_KNOWN_2", 20, "PAYMENT", 620.0),
            ("tx-h-3", "REC_KNOWN_1", 32, "TRANSFER", 750.0),
            ("tx-h-4", "REC_KNOWN_2", 45, "PAYMENT", 540.0),
            ("tx-h-5", "REC_KNOWN_1", 60, "PAYMENT", 590.0),
        ]
        for tx_id, rec, step, tx_type, amt in history:
            repo.add_transaction(
                transaction_id=tx_id,
                account_id="ACC_ESTABLISHED",
                recipient_id=rec,
                step=step,
                transaction_type=tx_type,
                amount=amt,
                is_fraud_label=False,
            )
        session.commit()
    return test_db_manager


@pytest.fixture()
def api_client(
    seeded_db_manager: DatabaseManager,
    trained_artifacts_dir: Path,
) -> TestClient:
    """FastAPI TestClient backed by real trained session artifacts and isolated test DB."""
    settings = Settings(
        app_env="test",
        database_url=seeded_db_manager.database_url,
        model_artifact_dir=trained_artifacts_dir,
        log_level="WARNING",
    )
    model_service = HybridModelService(
        ml_artifact_dir=trained_artifacts_dir / "ml",
        dl_artifact_dir=trained_artifacts_dir / "dl",
    )
    model_service.load_all(raise_on_missing=True)
    app = create_app(
        settings=settings,
        db_manager=seeded_db_manager,
        model_service=model_service,
    )
    with TestClient(app) as client:
        yield client
