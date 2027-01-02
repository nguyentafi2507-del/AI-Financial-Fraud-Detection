"""Integration tests for transaction idempotency, SHAP, alert queue, and append-only decisions."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_evaluate_idempotency_and_duplicate_conflict(api_client: TestClient) -> None:
    payload = {
        "transaction_id": "idem-tx-001",
        "account_id": "ACC_ESTABLISHED",
        "recipient_id": "C_NEW_RECIPIENT_77",
        "step": 60,
        "transaction_type": "TRANSFER",
        "amount": 950_000.0,
        "old_balance_org": 950_000.0,
    }

    first = api_client.post("/api/v1/transactions/evaluate", json=payload)
    assert first.status_code == 200
    body1 = first.json()
    assert len(body1["feature_contributions"]) >= 1
    assert body1["risk_level"] in {"UNUSUAL", "HIGH_RISK"}
    assert body1["alert_id"] is not None

    # Exact replay with same transaction_id & identical payload returns cached assessment (idempotent)
    second = api_client.post("/api/v1/transactions/evaluate", json=payload)
    assert second.status_code == 200
    body2 = second.json()
    assert body2["assessment_id"] == body1["assessment_id"]
    assert body2["alert_id"] == body1["alert_id"]

    # Same transaction_id with DIFFERENT amount MUST return 409 conflict
    tampered = {**payload, "amount": 123_456.0}
    conflict = api_client.post("/api/v1/transactions/evaluate", json=tampered)
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "DUPLICATE_TRANSACTION_CONFLICT"

    # Verify old_balance_org persisted and returned in account transaction history
    txns = api_client.get("/api/v1/accounts/ACC_ESTABLISHED/transactions").json()["items"]
    saved = next(t for t in txns if t["transaction_id"] == "idem-tx-001")
    assert saved["old_balance_org"] == 950_000.0


def test_alert_queue_detail_two_sided_history_and_optimistic_lock_decisions(
    api_client: TestClient,
) -> None:
    # Log in as demo analyst to get a real signed Bearer token
    login = api_client.post("/api/v1/auth/login", json={"demo_role": "analyst"})
    assert login.status_code == 200
    token = login.json()["token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    # Trigger a high-risk transaction that creates an alert
    eval_resp = api_client.post(
        "/api/v1/transactions/evaluate",
        json={
            "transaction_id": "alert-flow-tx-001",
            "account_id": "ACC_ESTABLISHED",
            "recipient_id": "C_MULE_TARGET_01",
            "step": 65,
            "transaction_type": "TRANSFER",
            "amount": 1_200_000.0,
            "old_balance_org": 1_200_000.0,
        },
    )
    assert eval_resp.status_code == 200
    alert_id = eval_resp.json()["alert_id"]
    assert alert_id is not None

    # List alerts (OPEN filter + KPI summary)
    list_resp = api_client.get("/api/v1/alerts?status=OPEN&sort_by=risk_score&sort_order=desc")
    assert list_resp.status_code == 200
    list_body = list_resp.json()
    assert list_body["total"] >= 1
    assert list_body["summary"]["open_count"] >= 1
    assert any(item["alert_id"] == alert_id for item in list_body["items"])

    # Get alert detail -> verifies 2-sided history + SHAP + signals + version=1
    detail_resp = api_client.get(f"/api/v1/alerts/{alert_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["status"] == "OPEN"
    assert detail["version"] == 1
    assert detail["old_balance_org"] == 1_200_000.0
    assert len(detail["feature_contributions"]) >= 1
    assert len(detail["sender_recent_transactions"]) >= 1
    assert len(detail["recipient_recent_transactions"]) >= 1
    assert detail["decisions"] == []

    # Invalid decision (e.g. CONFIRMED_FRAUD) MUST be rejected with 422
    bad_dec = api_client.post(
        f"/api/v1/alerts/{alert_id}/decisions",
        headers=auth_headers,
        json={"decision": "CONFIRMED_FRAUD", "expected_version": 1},
    )
    assert bad_dec.status_code == 422

    # Decision 1: NEEDS_REVIEW -> status transitions OPEN -> IN_REVIEW, version 1 -> 2
    dec1 = api_client.post(
        f"/api/v1/alerts/{alert_id}/decisions",
        headers=auth_headers,
        json={
            "decision": "NEEDS_REVIEW",
            "note": "Đang chờ gọi xác minh khách hàng",
            "expected_version": 1,
        },
    )
    assert dec1.status_code == 200
    d1_body = dec1.json()
    assert d1_body["status"] == "IN_REVIEW"
    assert d1_body["version"] == 2
    assert len(d1_body["decisions"]) == 1
    assert "analyst_demo" in d1_body["decisions"][0]["reviewed_by"]

    # Optimistic locking check: submitting stale expected_version=1 MUST return 409
    stale = api_client.post(
        f"/api/v1/alerts/{alert_id}/decisions",
        headers=auth_headers,
        json={
            "decision": "FALSE_ALARM",
            "note": "Stale client attempt",
            "expected_version": 1,
        },
    )
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "VERSION_CONFLICT"

    # Decision 2: SUSPICIOUS with expected_version=2 -> CLOSED, version 3, append-only (2 records!)
    dec2 = api_client.post(
        f"/api/v1/alerts/{alert_id}/decisions",
        headers=auth_headers,
        json={
            "decision": "SUSPICIOUS",
            "note": "Khách hàng xác nhận không thực hiện giao dịch này",
            "expected_version": 2,
        },
    )
    assert dec2.status_code == 200
    d2_body = dec2.json()
    assert d2_body["status"] == "CLOSED"
    assert d2_body["version"] == 3
    assert len(d2_body["decisions"]) == 2
    recorded_decisions = {d["decision"] for d in d2_body["decisions"]}
    assert recorded_decisions == {"NEEDS_REVIEW", "SUSPICIOUS"}
