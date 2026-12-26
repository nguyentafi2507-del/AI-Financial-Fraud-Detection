# 07 — Data & Database Design

## 1. Mục tiêu lưu trữ

PostgreSQL trong MVP dùng để lưu dữ liệu demo và kết quả inference, không phải data warehouse.

## 2. Bảng đề xuất

### `accounts`
| Column | Type | Notes |
|---|---|---|
| `account_id` | VARCHAR / TEXT | Primary key; synthetic ID |
| `created_at` | TIMESTAMP | Thời điểm tạo record |
| `metadata` | JSONB | Metadata không nhạy cảm, tùy chọn |

### `transactions`
| Column | Type | Notes |
|---|---|---|
| `transaction_id` | VARCHAR / TEXT | Primary key |
| `account_id` | VARCHAR / TEXT | Account gửi |
| `recipient_id` | VARCHAR / TEXT | Account nhận |
| `step` | INTEGER | PaySim simulation step |
| `transaction_type` | VARCHAR | CASH_IN, CASH_OUT, DEBIT, PAYMENT, TRANSFER |
| `amount` | NUMERIC | Số tiền synthetic |
| `is_fraud_label` | BOOLEAN | Chỉ dành cho dữ liệu offline/evaluation; không đưa vào inference input |
| `created_at` | TIMESTAMP | Thời điểm record được import |

### `account_profiles`
| Column | Type | Notes |
|---|---|---|
| `profile_id` | UUID | Primary key |
| `account_id` | TEXT | Account |
| `as_of_step` | INTEGER | Profile được tính đến thời điểm nào |
| `profile_json` | JSONB | Behavioral statistics |
| `feature_version` | VARCHAR | Version schema |

### `risk_assessments`
| Column | Type | Notes |
|---|---|---|
| `assessment_id` | UUID | Primary key |
| `transaction_id` | TEXT | Transaction được đánh giá |
| `fraud_score` | FLOAT | XGBoost output |
| `anomaly_score` | FLOAT | GRU output |
| `rule_score` | FLOAT | Rule aggregation |
| `risk_score` | FLOAT | Hybrid score |
| `risk_level` | VARCHAR | NORMAL/UNUSUAL/HIGH_RISK |
| `model_version` | VARCHAR | Model version |
| `created_at` | TIMESTAMP | Thời điểm đánh giá |

### `assessment_reasons`
| Column | Type | Notes |
|---|---|---|
| `reason_id` | UUID | Primary key |
| `assessment_id` | UUID | Foreign key |
| `rule_id` | TEXT | Rule/signal identifier |
| `description` | TEXT | Explanation |
| `severity` | VARCHAR | LOW/MEDIUM/HIGH |

## 3. Data flow

- Dataset gốc được giữ trong `data/raw/`.
- Cleaned data hoặc derived files trong `data/processed/`.
- Database lưu dữ liệu cần thiết cho demo và lịch sử đánh giá.
- Model artifacts nằm trong `artifacts/`.
- Không commit dữ liệu lớn hoặc thông tin nhạy cảm.

## 4. Database principles

- Dùng primary key và foreign key.
- Tạo index cho `account_id`, `step`, `transaction_id`, `created_at`.
- Dùng migration tool (Alembic) nếu có SQLAlchemy.
- Không lưu credentials trong source code.
- Dùng synthetic IDs và dữ liệu giả lập.
- Tách nhãn offline/evaluation khỏi đường inference.

## 5. MVP simplification

Nếu tiến độ bị trễ, có thể dùng SQLite để hoàn thiện pipeline trước. Nếu đổi, phải cập nhật kiến trúc, setup và README; không mô tả dự án là đã dùng PostgreSQL khi chưa dùng.
