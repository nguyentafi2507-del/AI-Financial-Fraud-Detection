# 07 — Data & Database Design (Implemented v2.1)

## 1. Mục tiêu lưu trữ

Cơ sở dữ liệu (PostgreSQL khi chạy Docker/Production, SQLite khi chạy test/local) lưu trữ trọn vẹn dữ liệu giao dịch khách hàng, hồ sơ hành vi, kết quả chấm điểm AI (kèm TreeSHAP), hàng đợi cảnh báo và nhật ký quyết định kiểm toán của chuyên viên ngân hàng.

Toàn bộ lược đồ được định nghĩa trong `backend/database/models.py` và quản lý bằng Alembic migration `backend/alembic/versions/0001_initial_fraud_schema.py`.

## 2. Cấu trúc 8 bảng hiện tại

### 1. `users` (Chuyên viên / Quản trị nội bộ)
| Column | Type | Notes |
|---|---|---|
| `user_id` | VARCHAR(36) | Primary key (UUID) |
| `username` | VARCHAR(64) | Unique, indexed |
| `display_name` | VARCHAR(128) | Tên hiển thị trên giao diện & audit trail |
| `password_hash` | VARCHAR(256) | Salted PBKDF2-SHA256 |
| `role` | VARCHAR(32) | `analyst` hoặc `admin` |
| `created_at` | TIMESTAMP(TZ) | Thời điểm tạo |

### 2. `accounts` (Tài khoản khách hàng giả lập)
| Column | Type | Notes |
|---|---|---|
| `account_id` | VARCHAR(128) | Primary key (synthetic ID) |
| `created_at` | TIMESTAMP(TZ) | Thời điểm tạo record |
| `metadata` | JSON / JSONB | Metadata không nhạy cảm |

### 3. `transactions` (Giao dịch lịch sử & giao dịch gửi chấm điểm)
| Column | Type | Notes |
|---|---|---|
| `transaction_id` | VARCHAR(128) | Primary key (dùng cho idempotency) |
| `account_id` | VARCHAR(128) | Foreign key → `accounts`, indexed |
| `recipient_id` | VARCHAR(128) | Tài khoản nhận, indexed |
| `step` | INTEGER | Mốc giờ PaySim, indexed |
| `transaction_type` | VARCHAR(32) | `CASH_IN`, `CASH_OUT`, `DEBIT`, `PAYMENT`, `TRANSFER` |
| `amount` | NUMERIC(18, 2) | Giá trị giao dịch |
| `old_balance_org` | NUMERIC(18, 2) | Số dư người gửi **trước** giao dịch (nullable, dùng để đồng nhất batch/online) |
| `is_fraud_label` | BOOLEAN | **Chỉ dùng offline evaluation**; tuyệt đối không đọc trong đường inference |
| `created_at` | TIMESTAMP(TZ) | Thời điểm ghi nhận |

**Composite Indexes:**
- `ix_transactions_account_step (account_id, step)` — tăng tốc lấy lịch sử người gửi.
- `ix_transactions_recipient_step (recipient_id, step)` — tăng tốc lấy lịch sử dòng tiền vào người nhận (`RecipientRollingState` và tab Người nhận 2 phía).

### 4. `account_profiles` (Ảnh chụp hồ sơ hành vi tại thời điểm chấm điểm)
| Column | Type | Notes |
|---|---|---|
| `profile_id` | VARCHAR(36) | Primary key (UUID) |
| `account_id` | VARCHAR(128) | Foreign key → `accounts` |
| `as_of_step` | INTEGER | Thời điểm tính hồ sơ |
| `profile_json` | JSON / JSONB | Thống kê hành vi (median, p90, top recipients...) |
| `feature_version` | VARCHAR(32) | Phiên bản schema (`v2.0.0`) |
| `created_at` | TIMESTAMP(TZ) | Thời điểm lưu |

### 5. `risk_assessments` (Kết quả chấm điểm Hybrid AI)
| Column | Type | Notes |
|---|---|---|
| `assessment_id` | VARCHAR(36) | Primary key (UUID) |
| `transaction_id` | VARCHAR(128) | Foreign key → `transactions` |
| `account_id` | VARCHAR(128) | Foreign key → `accounts` |
| `fraud_score` | FLOAT | Điểm XGBoost |
| `anomaly_score` | FLOAT | Điểm GRU Autoencoder |
| `rule_score` | FLOAT | Điểm tổng hợp bộ luật |
| `risk_score` | FLOAT | Điểm rủi ro tổng hợp Hybrid |
| `risk_level` | VARCHAR(32) | `NORMAL` / `UNUSUAL` / `HIGH_RISK` |
| `insufficient_history` | BOOLEAN | Cờ Cold-start |
| `model_version` | VARCHAR(64) | Phiên bản model artifact |
| `recommendations_json` | JSON / JSONB | Danh sách khuyến nghị |
| `limitations_json` | JSON / JSONB | Danh sách giới hạn minh bạch |
| `shap_contributions_json` | JSON / JSONB | Top-5 đóng góp đặc trưng TreeSHAP tiếng Việt |
| `created_at` | TIMESTAMP(TZ) | Thời điểm đánh giá |

### 6. `assessment_reasons` (Chi tiết từng luật kích hoạt)
| Column | Type | Notes |
|---|---|---|
| `reason_id` | VARCHAR(36) | Primary key (UUID) |
| `assessment_id` | VARCHAR(36) | Foreign key → `risk_assessments` |
| `rule_id` | VARCHAR(128) | Mã luật hành vi |
| `description` | TEXT | Mô tả chi tiết |
| `severity` | VARCHAR(16) | `LOW` / `MEDIUM` / `HIGH` |

### 7. `alerts` (Hàng đợi cảnh báo cho Chuyên viên)
| Column | Type | Notes |
|---|---|---|
| `alert_id` | VARCHAR(36) | Primary key (UUID) |
| `assessment_id` | VARCHAR(36) | Unique Foreign key → `risk_assessments` (1-1) |
| `transaction_id` | VARCHAR(128) | Foreign key → `transactions` |
| `account_id` | VARCHAR(128) | Foreign key → `accounts` |
| `recipient_id` | VARCHAR(128) | Tài khoản nhận |
| `amount` | NUMERIC(18, 2) | Giá trị giao dịch (phục vụ sắp xếp nhanh) |
| `risk_score` | FLOAT | Điểm rủi ro (indexed, phục vụ ưu tiên xử lý) |
| `risk_level` | VARCHAR(32) | `UNUSUAL` hoặc `HIGH_RISK` |
| `status` | VARCHAR(24) | `OPEN` → `IN_REVIEW` → `CLOSED` |
| `version` | INTEGER | Optimistic locking counter (tăng mỗi lần duyệt, chống ghi đè đồng thời) |
| `created_at` / `updated_at` | TIMESTAMP(TZ) | Thời điểm tạo và cập nhật cuối |

### 8. `alert_decisions` (Nhật ký quyết định Append-Only)
| Column | Type | Notes |
|---|---|---|
| `decision_id` | VARCHAR(36) | Primary key (UUID) |
| `alert_id` | VARCHAR(36) | Foreign key → `alerts` |
| `decision` | VARCHAR(32) | `SUSPICIOUS` / `FALSE_ALARM` / `NEEDS_REVIEW` (tuyệt đối không có `CONFIRMED_FRAUD`) |
| `note` | TEXT | Ghi chú đối soát của chuyên viên |
| `reviewed_by` | VARCHAR(128) | Danh tính chuyên viên lấy từ Bearer token hoặc trường gửi lên |
| `reviewed_at` | TIMESTAMP(TZ) | Thời điểm ra quyết định |

## 3. Nguyên tắc an toàn dữ liệu

- Tuyệt đối tách nhãn offline `is_fraud_label` khỏi tất cả câu truy vấn inference (`AccountRepository.get_prior_transactions_df` và `get_prior_context_transactions_df` không bao giờ SELECT cột `is_fraud_label`).
- `alert_decisions` là bảng **append-only** (chỉ thêm dòng mới, không sửa/xóa bản ghi cũ) để đảm bảo dấu vết kiểm toán (audit trail) ngân hàng.
- Tích hợp `_ensure_incremental_columns()` trong `DatabaseManager.init_db()` để DB local cũ vẫn tự động bổ sung các cột/index mới mà không làm mất dữ liệu đang có.
