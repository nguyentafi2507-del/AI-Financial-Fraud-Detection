"""Integration tests for internal bank analyst auth, signed tokens, and demo accounts."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_list_demo_customer_accounts_and_demo_role_login(api_client: TestClient) -> None:
    resp = api_client.get("/api/v1/auth/demo-accounts")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 2
    ids = [item["account_id"] for item in body["items"]]
    assert "ACC_ESTABLISHED" in ids
    assert "ACC_COLDSTART" in ids
    # Established accounts should be ordered before cold-start accounts
    assert body["items"][0]["account_id"] == "ACC_ESTABLISHED"
    assert body["items"][0]["is_cold_start"] is False

    # 1-tap Demo Analyst login
    analyst_resp = api_client.post(
        "/api/v1/auth/login",
        json={"demo_role": "analyst"},
    )
    assert analyst_resp.status_code == 200
    sess = analyst_resp.json()
    assert sess["role"] == "analyst"
    assert sess["username"] == "analyst_demo"
    assert sess["is_demo"] is True
    assert sess["token"].startswith("fs1.")

    # Verify /me endpoint validates Bearer token
    me_resp = api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {sess['token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["username"] == "analyst_demo"

    # Tampered token rejected with 401
    bad_me = api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer fs1.invalid.signature"},
    )
    assert bad_me.status_code == 401

    # 1-tap Demo Admin login
    admin_resp = api_client.post(
        "/api/v1/auth/login",
        json={"demo_role": "admin"},
    )
    assert admin_resp.status_code == 200
    assert admin_resp.json()["role"] == "admin"

    # Backward-compatible 1-tap sample customer account focus
    sample_resp = api_client.post(
        "/api/v1/auth/login",
        json={"demo_account_id": "ACC_ESTABLISHED"},
    )
    assert sample_resp.status_code == 200
    assert sample_resp.json()["account_id"] == "ACC_ESTABLISHED"
    assert sample_resp.json()["history_count"] == 5


def test_register_and_login_analyst_account(api_client: TestClient) -> None:
    reg = api_client.post(
        "/api/v1/auth/register",
        json={
            "display_name": "Lê Hoàng Anh",
            "username": "hoanganh_risk",
            "password": "secret123",
            "role": "analyst",
        },
    )
    assert reg.status_code == 200
    reg_body = reg.json()
    assert reg_body["display_name"] == "Lê Hoàng Anh"
    assert reg_body["username"] == "hoanganh_risk"
    assert reg_body["role"] == "analyst"
    assert reg_body["is_demo"] is False
    assert reg_body["token"].startswith("fs1.")

    # Duplicate username -> 409
    dup = api_client.post(
        "/api/v1/auth/register",
        json={
            "display_name": "Trùng Tên",
            "username": "hoanganh_risk",
            "password": "otherpassword",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["detail"]["code"] == "USERNAME_EXISTS"

    # Wrong password -> 401
    bad_login = api_client.post(
        "/api/v1/auth/login",
        json={"username": "hoanganh_risk", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["detail"]["code"] == "INVALID_CREDENTIALS"

    # Correct password -> 200
    ok_login = api_client.post(
        "/api/v1/auth/login",
        json={"username": "hoanganh_risk", "password": "secret123"},
    )
    assert ok_login.status_code == 200
    assert ok_login.json()["username"] == "hoanganh_risk"
