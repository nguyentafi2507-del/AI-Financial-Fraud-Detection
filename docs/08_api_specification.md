# 08 — API Specification (Implemented v1.0)

API contract đã triển khai tại `backend/api/` (Swagger UI: `http://localhost:8000/docs`).

Base URL local: `http://localhost:8000` (hoặc truy cập qua Nginx proxy của frontend tại `http://localhost:3000/api/...` và `http://localhost:3000/health`).

## 1. Health check

`GET /health`

Response:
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

Health check không nên trả secrets hoặc đường dẫn nội bộ.

## 2. Evaluate transaction

`POST /api/v1/transactions/evaluate`

Request example:
```json
{
  "transaction_id": "demo-tx-001",
  "account_id": "demo-account-001",
  "recipient_id": "demo-recipient-009",
  "step": 500,
  "transaction_type": "TRANSFER",
  "amount": 250000.0
}
```

Response example:
```json
{
  "assessment_id": "8e1c2f70-4c9c-4e13-8a72-123456789abc",
  "transaction_id": "demo-tx-001",
  "account_id": "demo-account-001",
  "fraud_score": 0.82,
  "anomaly_score": 0.76,
  "rule_score": 0.5,
  "risk_score": 0.74,
  "risk_level": "HIGH_RISK",
  "insufficient_history": false,
  "signals": [
    {
      "rule_id": "NEW_RECIPIENT",
      "severity": "MEDIUM",
      "description": "Recipient has not appeared in the available account history.",
      "observed_value": "demo-recipient-009",
      "baseline_value": "4 prior recipients"
    }
  ],
  "reasons": [
    "[NEW_RECIPIENT] Recipient has not appeared in the available account history."
  ],
  "recommendations": [
    "Verify the recipient identity and amount through an independent, trusted channel.",
    "If you did not initiate this transaction, contact your financial provider using its official contact channel."
  ],
  "limitations": [
    "This is an automated risk assessment for decision support, not confirmation of fraud."
  ],
  "model_version": "v1.0.0-baseline",
  "evaluated_at": "2026-12-30T03:00:00Z"
}
```

Các giá trị trong response là ví dụ minh họa, không phải kết quả thật.

## 2b. List synthetic accounts

`GET /api/v1/accounts`

Query parameters: `limit` (mặc định 50), `offset` (mặc định 0). Trả danh sách tài khoản giả lập có sẵn trong DB để phục vụ bộ chọn tài khoản trên Mobile Frontend.

## 3. Account profile

`GET /api/v1/accounts/{account_id}/profile`

Trả về:
- history count.
- average/median amount.
- transaction type distribution.
- recent activity summary.
- recipient summary.
- profile as-of time.
- insufficient history flag.

Không trả dữ liệu cá nhân thật.

## 4. Assessment history

`GET /api/v1/accounts/{account_id}/assessments`

Query parameters:
- `limit`
- `offset`

Trả về các lần đánh giá gần đây của account.

## 5. Transaction history (optional)

`GET /api/v1/accounts/{account_id}/transactions`

Chỉ cần nếu dashboard cần hiển thị giao dịch lịch sử. Giới hạn số lượng và phân trang.

## 6. Error format

Ví dụ:
```json
{
  "detail": {
    "code": "ACCOUNT_NOT_FOUND",
    "message": "The requested account does not exist."
  }
}
```

Các lỗi dự kiến:
- `ACCOUNT_NOT_FOUND`
- `INVALID_TRANSACTION_TYPE`
- `INVALID_AMOUNT`
- `INSUFFICIENT_HISTORY`
- `MODEL_NOT_READY`
- `DATABASE_ERROR`

`INSUFFICIENT_HISTORY` có thể là warning trong response thay vì HTTP error, tùy quyết định triển khai.

## 7. Validation

- `amount` phải là số hữu hạn và không âm.
- `step` phải là integer hợp lệ.
- `transaction_type` thuộc tập giá trị cho phép.
- IDs không được rỗng.
- Chặn payload quá lớn.
- Không cho client gửi trực tiếp fraud label để làm input inference.

## 8. API implementation notes

- Dùng Pydantic schemas.
- Tách route khỏi service.
- Không load model lại mỗi request.
- Dùng dependency injection cho DB session.
- Log request ID, latency và status; tránh log dữ liệu nhạy cảm.
- Viết tests cho valid request, invalid request, missing account và model unavailable.
