# Technical Design — Version 1.0

> **Status:** PROPOSED / PLANNED — chưa triển khai, chưa được runtime-verified.

## 1. System mode

Historical + New Transaction:
- hệ thống có lịch sử giao dịch đã lưu.
- người dùng gửi một giao dịch mới cần đánh giá.
- feature extractor dùng history trước transaction time.
- sau đánh giá, transaction có thể được thêm vào history theo mô phỏng, nhưng phải tuân thủ quy tắc label/ground truth và không cập nhật bằng dữ liệu tương lai.

## 2. Detection components

- XGBoost classifier.
- GRU Autoencoder.
- Rule engine.
- Risk assessment engine.
- Template-based recommendation engine.

## 3. Risk score proposal

`risk_score = w_fraud * fraud_score + w_anomaly * anomaly_score + w_rules * rule_score`

Điều kiện:
- scores được chuẩn hóa.
- weights được chọn bằng validation.
- risk score là ranking/decision support score, không tự động là xác suất.
- thresholds được chọn bằng validation theo mục tiêu precision/recall và cảnh báo sai.

## 4. Risk levels

- `NORMAL`
- `UNUSUAL`
- `HIGH_RISK`

Không dùng `CONFIRMED_FRAUD` nếu chưa có xác nhận độc lập.

## 5. API service boundary

`TransactionEvaluationService` điều phối:
1. load account history.
2. build features.
3. call model predictors.
4. call rule engine.
5. call risk engine.
6. call recommendation engine.
7. persist assessment.
8. return response.

## 6. Model contract

Mỗi predictor cần:
- `load_artifacts(...)`
- `predict(...)`
- `get_model_metadata()`

Model inference phải kiểm tra feature schema và input shape. Không load model lại ở mỗi request.

## 7. Database contract

Tối thiểu lưu:
- transaction.
- account profile snapshot.
- risk assessment.
- assessment reasons.

Offline fraud labels cần được tách khỏi request inference.

## 8. Non-functional requirements

- reproducible preprocessing.
- deterministic test fixtures.
- structured logging.
- controlled error handling.
- no secrets in source.
- no raw personal financial data.
- local demo startup documented.

## 9. Open decisions

Các quyết định sau phải chốt sau EDA:
- sequence length N.
- sequence feature encoding.
- normalization strategy.
- anomaly reconstruction loss.
- risk fusion weights.
- alert thresholds.
- exact temporal split boundaries.
