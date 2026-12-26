"""Integration tests for FastAPI endpoints, validation, error handling, and persistence."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from api.main import create_app
from database.connection import DatabaseManager
from src.common.config import Settings
from src.models.inference import HybridModelService


def test_health_endpoint_ok(api_client: TestClient) -> None:
    resp = api_client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["models"] == {"xgboost": "loaded", "gru_autoencoder": "loaded"}


def test_evaluate_transaction_and_history_persistence(api_client: TestClient) -> None:
    payload = {
        "transaction_id": "demo-tx-001",
        "account_id": "ACC_ESTABLISHED",
        "recipient_id": "REC_NEW_999",
        "step": 62,
        "transaction_type": "TRANSFER",
        "amount": 250000.0,
    }
    resp = api_client.post("/api/v1/transactions/evaluate", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    assert data["transaction_id"] == "demo-tx-001"
    assert data["account_id"] == "ACC_ESTABLISHED"
    assert 0.0 <= data["fraud_score"] <= 1.0
    assert 0.0 <= data["anomaly_score"] <= 1.0
    assert 0.0 <= data["rule_score"] <= 1.0
    assert 0.0 <= data["risk_score"] <= 1.0
    assert data["risk_level"] in {"NORMAL", "UNUSUAL", "HIGH_RISK"}
    assert data["insufficient_history"] is False
    assert len(data["signals"]) >= 1
    assert len(data["recommendations"]) >= 1
    assert len(data["limitations"]) >= 1

    # Verify persisted assessment is retrievable via assessments endpoint
    hist_resp = api_client.get("/api/v1/accounts/ACC_ESTABLISHED/assessments")
    assert hist_resp.status_code == 200
    hist = hist_resp.json()
    assert hist["total"] == 1
    assert hist["items"][0]["transaction_id"] == "demo-tx-001"
    assert hist["items"][0]["assessment_id"] == data["assessment_id"]


def test_cold_start_account_evaluation_and_profile(api_client: TestClient) -> None:
    prof = api_client.get("/api/v1/accounts/ACC_COLDSTART/profile")
    assert prof.status_code == 200
    prof_body = prof.json()
    assert prof_body["history_count"] == 0
    assert prof_body["insufficient_history"] is True

    eval_resp = api_client.post(
        "/api/v1/transactions/evaluate",
        json={
            "transaction_id": "cold-tx-001",
            "account_id": "ACC_COLDSTART",
            "recipient_id": "REC_1",
            "step": 10,
            "transaction_type": "PAYMENT",
            "amount": 120.0,
        },
    )
    assert eval_resp.status_code == 200
    body = eval_resp.json()
    assert body["insufficient_history"] is True
    assert any("insufficient prior transaction history" in lim.lower() for lim in body["limitations"])


def test_validation_and_error_cases(api_client: TestClient) -> None:
    # Unknown account -> 404 ACCOUNT_NOT_FOUND
    r404 = api_client.post(
        "/api/v1/transactions/evaluate",
        json={
            "transaction_id": "tx-missing-acc",
            "account_id": "DOES_NOT_EXIST",
            "recipient_id": "R1",
            "step": 10,
            "transaction_type": "PAYMENT",
            "amount": 100.0,
        },
    )
    assert r404.status_code == 404
    assert r404.json()["detail"]["code"] == "ACCOUNT_NOT_FOUND"

    # Negative amount -> 422 INVALID_AMOUNT
    r_amt = api_client.post(
        "/api/v1/transactions/evaluate",
        json={
            "transaction_id": "tx-neg",
            "account_id": "ACC_ESTABLISHED",
            "recipient_id": "R1",
            "step": 70,
            "transaction_type": "PAYMENT",
            "amount": -50.0,
        },
    )
    assert r_amt.status_code == 422
    assert r_amt.json()["detail"]["code"] == "INVALID_AMOUNT"

    # Invalid transaction type -> 422 INVALID_TRANSACTION_TYPE
    r_type = api_client.post(
        "/api/v1/transactions/evaluate",
        json={
            "transaction_id": "tx-badtype",
            "account_id": "ACC_ESTABLISHED",
            "recipient_id": "R1",
            "step": 70,
            "transaction_type": "WIRE_TRANSFER",
            "amount": 100.0,
        },
    )
    assert r_type.status_code == 422
    assert r_type.json()["detail"]["code"] == "INVALID_TRANSACTION_TYPE"

    # Client attempting to inject fraud label -> rejected by extra="forbid"
    r_label = api_client.post(
        "/api/v1/transactions/evaluate",
        json={
            "transaction_id": "tx-inject",
            "account_id": "ACC_ESTABLISHED",
            "recipient_id": "R1",
            "step": 70,
            "transaction_type": "PAYMENT",
            "amount": 100.0,
            "isFraud": 1,
        },
    )
    assert r_label.status_code == 422


def test_missing_model_artifacts_returns_503_not_fake_scores(
    seeded_db_manager: DatabaseManager, tmp_path: Path
) -> None:
    empty_artifacts = tmp_path / "empty_artifacts"
    settings = Settings(
        app_env="test",
        database_url=seeded_db_manager.database_url,
        model_artifact_dir=empty_artifacts,
        log_level="WARNING",
    )
    model_service = HybridModelService(empty_artifacts / "ml", empty_artifacts / "dl")
    app = create_app(settings=settings, db_manager=seeded_db_manager, model_service=model_service)

    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["status"] == "degraded"
        assert h.json()["models"] == {"xgboost": "not_loaded", "gru_autoencoder": "not_loaded"}

        r = client.post(
            "/api/v1/transactions/evaluate",
            json={
                "transaction_id": "tx-no-model",
                "account_id": "ACC_ESTABLISHED",
                "recipient_id": "R1",
                "step": 70,
                "transaction_type": "PAYMENT",
                "amount": 100.0,
            },
        )
        assert r.status_code == 503
        assert r.json()["detail"]["code"] == "MODEL_NOT_READY"
