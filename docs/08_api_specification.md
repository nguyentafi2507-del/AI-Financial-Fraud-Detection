# 08 — API Specification (Implemented v2.1)

API contract đầy đủ đã triển khai tại `backend/api/` (Swagger UI: `http://localhost:8000/docs`).

Base URL local: `http://localhost:8000` (hoặc qua Nginx proxy tại `http://localhost:3000/api/...` và `http://localhost:3000/health`).

## 1. Health check

`GET /health`

```json
{
  "status": "ok",
  "database": "connected",
  "models": {
    "xgboost": "loaded",
    "gru_autoencoder": "loaded"
  }
}
```

## 2. Internal Bank Analyst Authentication

- `POST /api/v1/auth/register` — Tạo tài khoản chuyên viên/trưởng nhóm (`display_name`, `username`, `password`, `role`: `"analyst" | "admin"`). Trả `409 USERNAME_EXISTS` nếu trùng tên đăng nhập.
- `POST /api/v1/auth/login` — Đăng nhập qua:
  - `username` + `password` (kiểm tra PBKDF2-SHA256 trong bảng `users`), hoặc
  - `demo_role`: `"analyst"` | `"admin"` (vào nhanh 1 chạm vai trò mẫu), hoặc
  - `demo_account_id`: chọn nhanh 1 tài khoản khách hàng mẫu để mở ngay hồ sơ.
  - Trả về token có chữ ký HMAC-SHA256 kèm thời hạn (`fs1.<payload>.<sig>`).
- `GET /api/v1/auth/me` — Xác thực header `Authorization: Bearer <token>` (`401 UNAUTHORIZED` nếu thiếu/sai/hết hạn).
- `GET /api/v1/auth/demo-accounts` — Danh sách tài khoản khách hàng mẫu có sẵn trong DB.

## 3. Evaluate transaction (Idempotent + TreeSHAP + Auto-Alert)

`POST /api/v1/transactions/evaluate`

Request:
```json
{
  "transaction_id": "demo-tx-001",
  "account_id": "C123456789",
  "recipient_id": "C987654321",
  "step": 500,
  "transaction_type": "TRANSFER",
  "amount": 550000.0,
  "old_balance_org": 550000.0
}
```

**Idempotency:**
- Gửi lại cùng `transaction_id` với **cùng nội dung** → trả về ngay kết quả `assessment_id` / `alert_id` đã lưu (không tạo bản ghi trùng).
- Gửi lại cùng `transaction_id` với **nội dung khác** → trả lỗi `409 DUPLICATE_TRANSACTION_CONFLICT`.

Response bổ sung `alert_id` (tự tạo khi `risk_level` là `UNUSUAL` hoặc `HIGH_RISK`) và `feature_contributions` (top-5 đóng góp **Exact TreeSHAP** giải thích bằng tiếng Việt):
```json
{
  "assessment_id": "8e1c2f70-4c9c-4e13-8a72-123456789abc",
  "transaction_id": "demo-tx-001",
  "account_id": "C123456789",
  "alert_id": "3c7c0d2e-9b14-4d89-a2f4-7c901b2c88e1",
  "fraud_score": 0.99,
  "anomaly_score": 0.88,
  "rule_score": 0.70,
  "risk_score": 0.94,
  "risk_level": "HIGH_RISK",
  "insufficient_history": false,
  "signals": [...],
  "feature_contributions": [
    {
      "feature": "is_emptying_account",
      "label_vi": "Giao dịch rút gần như toàn bộ số dư",
      "feature_value": 1.0,
      "shap_value": 3.42,
      "direction": "increase_risk",
      "summary_vi": "Giao dịch rút gần như toàn bộ số dư đẩy mức rủi ro tăng lên (+3.42)."
    }
  ],
  "reasons": [...],
  "recommendations": [...],
  "limitations": [...],
  "model_version": "v2.0.0-enhanced",
  "evaluated_at": "2027-01-02T09:00:00Z"
}
```

## 4. Alert Triage Queue & Analyst Decisions

### 4.1 List Alerts
`GET /api/v1/alerts?status=OPEN&risk_level=HIGH_RISK&sort_by=risk_score&sort_order=desc&limit=30&offset=0`
- Trả về `summary` (bộ đếm KPI toàn cục: `total_all`, `open_count`, `in_review_count`, `closed_count`, `high_risk_count`, `unusual_count`) và danh sách `items`.

### 4.2 Alert Detail (Case Dossier)
`GET /api/v1/alerts/{alert_id}`
- Trả về đầy đủ hồ sơ cảnh báo: thông tin giao dịch (kèm `old_balance_org`), 3 điểm thành phần, `feature_contributions` (TreeSHAP), `signals`, `recommendations`, `limitations`, **lịch sử 2 phía** (`sender_recent_transactions` và `recipient_recent_transactions`), `version` hiện tại và toàn bộ danh sách `decisions` theo thứ tự mới nhất.

### 4.3 Submit Analyst Decision (Append-Only + Optimistic Lock)
`POST /api/v1/alerts/{alert_id}/decisions`
- Header tùy chọn `Authorization: Bearer <token>` (tự động ghi danh tính chuyên viên vào `reviewed_by`).
- Request body (`extra="forbid"`):
```json
{
  "decision": "SUSPICIOUS",
  "note": "Đã gọi điện xác minh khách hàng, khách hàng báo không thực hiện lệnh này.",
  "expected_version": 1
}
```
- Giá trị hợp lệ cho `decision`: `SUSPICIOUS` | `FALSE_ALARM` | `NEEDS_REVIEW` (từ chối `CONFIRMED_FRAUD` bằng mã `422`).
- Quy tắc chuyển trạng thái: `NEEDS_REVIEW` → `IN_REVIEW`; `SUSPICIOUS` / `FALSE_ALARM` → `CLOSED`.
- **Optimistic Locking:** Nếu `expected_version` không khớp với `alert.version` hiện tại (có chuyên viên khác vừa cập nhật trước đó) → trả lỗi **`409 VERSION_CONFLICT`**.

## 5. Accounts & History Endpoints

- `GET /api/v1/accounts?limit=50&offset=0` — Danh sách tài khoản khách hàng.
- `GET /api/v1/accounts/{account_id}/profile` — Hồ sơ hành vi tổng hợp.
- `GET /api/v1/accounts/{account_id}/assessments?limit=20&offset=0` — Lịch sử chấm điểm rủi ro (kèm `alert_id` và `feature_contributions`).
- `GET /api/v1/accounts/{account_id}/transactions?limit=50&offset=0` — Lịch sử giao dịch (kèm `old_balance_org`).

## 6. Structured Error Format

```json
{
  "detail": {
    "code": "VERSION_CONFLICT",
    "message": "Cảnh báo đã được chuyên viên khác cập nhật..."
  }
}
```

Các mã lỗi chuẩn: `ACCOUNT_NOT_FOUND` (404), `ALERT_NOT_FOUND` (404), `UNAUTHORIZED` (401), `INVALID_CREDENTIALS` (401), `USERNAME_EXISTS` (409), `DUPLICATE_TRANSACTION_CONFLICT` (409), `VERSION_CONFLICT` (409), `PAYLOAD_TOO_LARGE` (413), `INVALID_TRANSACTION_TYPE` (422), `INVALID_AMOUNT` (422), `VALIDATION_ERROR` (422), `MODEL_NOT_READY` (503), `DATABASE_ERROR` (500).
