"""End-to-end smoke test covering seed -> profile -> evaluate -> persistence -> latency."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from api.main import create_app
from database.connection import DatabaseManager
from scripts.seed_demo_db import seed_database
from src.common.config import Settings
from src.models.inference import HybridModelService


def test_full_end_to_end_pipeline(
    tmp_path: Path,
    synthetic_paysim_df,
    trained_artifacts_dir: Path,
) -> None:
    csv_path = tmp_path / "e2e_synthetic.csv"
    synthetic_paysim_df.to_csv(csv_path, index=False)

    db_url = f"sqlite:///{(tmp_path / 'e2e.db').as_posix()}"
    n_accts, n_txns = seed_database(csv_path=csv_path, database_url=db_url, max_accounts=5)
    assert n_accts == 6
    assert n_txns > 0

    db_mgr = DatabaseManager(db_url)
    model_service = HybridModelService(
        ml_artifact_dir=trained_artifacts_dir / "ml",
        dl_artifact_dir=trained_artifacts_dir / "dl",
    )
    model_service.load_all(raise_on_missing=True)

    app = create_app(
        settings=Settings(
            app_env="test",
            database_url=db_url,
            model_artifact_dir=trained_artifacts_dir,
            log_level="WARNING",
        ),
        db_manager=db_mgr,
        model_service=model_service,
    )

    with TestClient(app) as client:
        # 1. List seeded accounts
        accts_resp = client.get("/api/v1/accounts")
        assert accts_resp.status_code == 200
        account_ids = [item["account_id"] for item in accts_resp.json()["items"]]
        established_id = next(a for a in account_ids if a != "C_COLDSTART_0001")

        # 2. Fetch behavioral profile
        prof_resp = client.get(f"/api/v1/accounts/{established_id}/profile")
        assert prof_resp.status_code == 200
        profile = prof_resp.json()
        assert profile["history_count"] >= 3
        next_step = int(profile["last_observed_step"]) + 1
        known_rec = profile["top_recipients"][0]["recipient_id"]

        # 3. Evaluate normal-looking transaction
        t0 = time.perf_counter()
        normal_resp = client.post(
            "/api/v1/transactions/evaluate",
            json={
                "transaction_id": "e2e-normal-1",
                "account_id": established_id,
                "recipient_id": known_rec,
                "step": next_step,
                "transaction_type": "PAYMENT",
                "amount": round(float(profile["median_amount"]), 2),
            },
        )
        normal_latency_ms = (time.perf_counter() - t0) * 1000.0
        assert normal_resp.status_code == 200
        normal_data = normal_resp.json()

        # 4. Evaluate suspicious spike transaction to brand-new recipient
        susp_resp = client.post(
            "/api/v1/transactions/evaluate",
            json={
                "transaction_id": "e2e-susp-1",
                "account_id": established_id,
                "recipient_id": "C_UNKNOWN_E2E_99999",
                "step": next_step,
                "transaction_type": "TRANSFER",
                "amount": round(max(float(profile["max_amount"]) * 8.0, 220_000.0), 2),
            },
        )
        assert susp_resp.status_code == 200
        susp_data = susp_resp.json()

        # Suspicious transaction should carry higher rule & risk scores than the normal baseline txn
        assert susp_data["rule_score"] > normal_data["rule_score"]
        assert susp_data["risk_score"] >= normal_data["risk_score"]
        assert normal_latency_ms < 5_000.0

        # 5. Verify both assessments persisted in DB
        hist_resp = client.get(f"/api/v1/accounts/{established_id}/assessments")
        assert hist_resp.status_code == 200
        hist = hist_resp.json()
        assert hist["total"] == 2
        returned_txns = {item["transaction_id"] for item in hist["items"]}
        assert returned_txns == {"e2e-normal-1", "e2e-susp-1"}

    db_mgr.dispose()
