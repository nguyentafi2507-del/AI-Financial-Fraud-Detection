# Báo Cáo Chi Tiết Triển Khai Khung Sườn & Baseline Dự Án

**Dự án:** AI-Powered Financial Fraud Detection & Behavioral Anomaly Analysis  
**Thư mục Repository:** `AI-Financial-Fraud-Detection/`  
**Phiên bản Baseline:** `v0.1.0` (`model_version = v1.0.0-baseline`, `feature_schema_version = 1.0.0`)  
**Ngày hoàn tất:** 26/12/2026  

> [!IMPORTANT]
> **Quy ước trạng thái trung thực (theo `README.md` & `docs/14_risks_and_limitations.md`):**
> - **Khung sườn mã nguồn, pipeline chống leakage, baseline models, API, DB, Dashboard, Docker & bộ test 25 cases:** `IMPLEMENTED` → `TESTED` → `VERIFIED` (trên dữ liệu synthetic smoke chuẩn schema PaySim).
> - **Huấn luyện & benchmark trên dữ liệu PaySim gốc từ Kaggle (`data/raw/paysim.csv`):** `NOT IMPLEMENTED` (do người dùng chưa tải file CSV từ Kaggle vào `data/raw/`). Mọi số liệu đánh giá trong mục 4 bên dưới **chỉ dùng để chứng minh pipeline chạy đúng end-to-end**, không thay thế kết quả trên PaySim thật.

---

## 1. Tổng Quan Kiến Trúc & Định Hướng Đã Triển Khai

Hệ thống được triển khai theo mô hình **Modular Monolith** đúng chuẩn tài liệu thiết kế (`docs/04_system_architecture.md` & `docs/10_repository_structure.md`), đặt gọn trong thư mục repo độc lập `AI-Financial-Fraud-Detection/` tách biệt hoàn toàn khỏi `Paper/` và `Dataset/` để sẵn sàng khởi tạo Git.

```mermaid
flowchart TD
    U["Demo Operator / Analyst"] --> UI["Streamlit Dashboard (dashboard/app.py)"]
    UI -->|"HTTP JSON"| API["FastAPI Backend (api/main.py)"]
    API --> VALID["Pydantic v2 Validation (extra=forbid)"]
    VALID --> SVC["TransactionEvaluationService"]
    SVC --> DBREAD["AccountRepository (History <= step, No Label)"]
    DBREAD --> FE["BehavioralFeatureExtractor (AccountRollingState)"]
    FE --> XGB["XGBoostFraudPredictor (Tabular 23 features)"]
    FE --> GRU["GRUAnomalyPredictor (Sequence len=8 x 9)"]
    FE --> RULE["RuleEngine (7 Interpretable Rules)"]
    XGB --> RISK["RiskAssessmentEngine (Weighted Fusion)"]
    GRU --> RISK
    RULE --> RISK
    RISK --> REC["RecommendationEngine (Human-in-the-Loop Templates)"]
    REC --> DBWRITE["PostgreSQL / SQLite (5 ORM Tables)"]
    REC --> API
    API --> UI
```

### Nguyên tắc cốt lõi được cưỡng chế bằng mã nguồn & test
1. **Chống Data Leakage tuyệt đối:** Không đọc nhãn `isFraud`, cờ `isFlaggedFraud`, hay các cột số dư hậu nghiệm (`newbalanceOrig`, `newbalanceDest`). Loại bỏ luôn `oldbalanceOrg`, `oldbalanceDest` khỏi tập feature mặc định v1.0.
2. **Đồng nhất Training – Inference (Zero Skew):** Cả pipeline huấn luyện batch và suy luận single-transaction trong API đều chạy qua cùng một máy trạng thái `AccountRollingState`.
3. **Không sinh điểm giả (Fail Loudly):** Nếu thiếu artifact mô hình, `GET /health` trả `"status": "degraded"` và `POST /api/v1/transactions/evaluate` trả HTTP `503 MODEL_NOT_READY`.
4. **Sử dụng có trách nhiệm (Human-in-the-Loop):** Hệ thống chỉ có 3 mức rủi ro (`NORMAL`, `UNUSUAL`, `HIGH_RISK`), tuyệt đối không tự gán nhãn `CONFIRMED_FRAUD`, không tự khóa tài khoản/hủy giao dịch, và luôn đính kèm danh sách giới hạn (`limitations`).

---

## 2. Môi Trường Thực Thi Đã Thiết Lập

- **Virtual Environment:** `AI-Financial-Fraud-Detection/.venv` tạo từ `Python 3.11.9` (đúng khuyến nghị `docs/09_environment_and_setup.md`).
- **Các thư viện cốt lõi đã cài và kiểm chứng import thành công:**

| Nhóm | Thư viện & Phiên bản đã cài |
|---|---|
| Core Scientific / ML | `numpy 2.4.6`, `pandas 3.1.2`, `scikit-learn 1.9.1`, `scipy 1.17.1`, `xgboost 3.2.0`, `joblib 1.6.0` |
| Deep Learning | `torch 2.16.0+cpu` |
| Backend & Validation | `fastapi 0.168.5`, `uvicorn 0.58.0`, `pydantic 2.14.4`, `httpx 0.29.0` |
| Database & Migrations | `sqlalchemy 2.1.10`, `psycopg 3.3.11` (`psycopg-binary`), `alembic 1.20.1` |
| Dashboard & Notebooks | `streamlit 1.69.0`, `matplotlib 3.11.2`, `seaborn 0.13.2`, `jupyterlab 4.7.0`, `ipykernel 7.4.0` |
| Testing & Config | `pytest 9.2.0`, `python-dotenv 1.2.5`, `requests 2.34.2` |

---

## 3. Chi Tiết Từng Phân Hệ Đã Xây Dựng

### 3.1. Cấu hình & Structured Logging (`src/common/`)
- **`src/common/config.py`**:
  - Quản lý cấu hình qua dataclass `Settings` nạp từ `.env` / biến môi trường (`DATABASE_URL`, `DATA_DIR`, `MODEL_ARTIFACT_DIR`, `API_BASE_URL`, `LOG_LEVEL`, `SEQUENCE_LENGTH`, `FEATURE_SCHEMA_VERSION`, `max_payload_bytes=65536`).
  - Định nghĩa bất biến các hằng số miền: `ALLOWED_TRANSACTION_TYPES` (`CASH_IN`, `CASH_OUT`, `DEBIT`, `PAYMENT`, `TRANSFER`), `PROHIBITED_INFERENCE_COLUMNS`, `AUDITED_EXCLUDED_BALANCE_COLUMNS`.
- **`src/common/logging_config.py`**:
  - `StructuredJsonFormatter` xuất log dạng JSON một dòng chuẩn hóa (timestamp UTC, level, logger, message, extra fields như `request_id`, `latency_ms`) và không log thông tin nhạy cảm / credentials.

### 3.2. Data Pipeline & Temporal Split (`src/data/`)
- **`src/data/loader.py`**:
  - `PaySimDataLoader`: kiểm tra đủ 11 cột bắt buộc của PaySim, kiểm tra missing values ở cột trọng yếu, kiểm tra `step >= 0`, `amount >= 0` hữu hạn, `type` hợp lệ và `isFraud` nhị phân.
  - Xuất `DatasetIntegrityReport` gồm kích thước file, SHA-256 prefix (16 ký tự), số dòng/cột, tỷ lệ fraud, phạm vi `step`, số tài khoản gửi/nhận duy nhất. Không chỉnh sửa raw CSV.
- **`src/data/preprocessing.py`**:
  - `clean_transactions()`: chuẩn hóa tên cột về canonical (`account_id`, `recipient_id`, `transaction_type`, `step`, `amount`, `transaction_id`, `event_order`), **tự động loại bỏ toàn bộ các cột leakage/balance** và sắp xếp ổn định (`mergesort`) theo `(step, _source_row_idx)`.
  - `temporal_train_val_test_split()`: cắt chia theo ranh giới giá trị `step` nguyên vẹn (mặc định 70% / 15% / 15%), cưỡng chế cứng `max(train.step) < min(val.step) <= max(val.step) < min(test.step)` và kiểm tra tối thiểu số ca dương tính trên mỗi split.
- **`reports/leakage_audit.md`**: báo cáo kiểm toán đầy đủ từng cột PaySim và cơ chế kiểm soát chống leakage.

### 3.3. Behavioral Profiling & Past-Only Feature Engineering (`src/behavioral/`)
- **`src/behavioral/schema.py`**:
  - `FeatureSchema` (v`1.0.0`) lưu cứng tên, thứ tự 23 đặc trưng tabular và 9 đặc trưng chuỗi (`sequence_length = 8`), lưu kèm mọi artifact để fail-fast nếu có lệch schema giữa training và inference.
- **`src/behavioral/profiler.py`**:
  - `AccountProfiler` & `AccountProfile`: tính hồ sơ hành vi tại thời điểm `as_of_step` (số giao dịch lịch sử, mean/std/median/p90/max amount, log-median & log-IQR chống lệch phân phối, phân bố loại giao dịch, số người nhận duy nhất, top 5 người nhận, khoảng cách thời gian trung bình, hoạt động 24h gần nhất và cờ `insufficient_history`).
- **`src/behavioral/feature_extractor.py`**:
  - Triển khai **`AccountRollingState`** sử dụng hàng đợi trượt `deque` theo thời gian ($O(N)$ toàn tập) cho 3 cửa sổ trượt chuẩn giờ mô phỏng PaySim:
    - Cửa sổ 1 giờ: $0 \le \text{step}_t - \text{step}_{\text{prev}} \le 1$
    - Cửa sổ 24 giờ: $0 \le \text{step}_t - \text{step}_{\text{prev}} \le 24$
    - Cửa sổ 7 ngày: $0 \le \text{step}_t - \text{step}_{\text{prev}} \le 168$
  - **23 Tabular Features (`TABULAR_FEATURE_NAMES`, v1.0.0):**
    1. Transaction-level (12): `amount_log`, `hour_of_day`, `hour_sin`, `hour_cos`, `type_CASH_IN`, `type_CASH_OUT`, `type_DEBIT`, `type_PAYMENT`, `type_TRANSFER`, `time_since_last_txn`, `has_history`, `is_new_recipient`.
    2. Account-level rolling & deviation (11): `history_count_log`, `txn_count_1h`, `txn_count_24h`, `total_amount_24h_log`, `avg_amount_7d_log`, `std_amount_7d_log`, `max_amount_7d_log`, `unique_recipients_24h`, `recipient_txn_count`, `amount_deviation` (tính bằng median & IQR trên `log1p(amount)` để bền vững trước outlier), `amount_to_max_ratio`.
  - **9 Sequence Features (`SEQUENCE_FEATURE_NAMES`, `seq_len = 8`)** với left-padding & `sequence_mask`:
    - Kênh liên tục/nhị phân (indices `0..3`): `amount_log`, `time_gap_log`, `txn_count_24h_log`, `is_new_recipient`.
    - Kênh phân loại one-hot (indices `4..8`): `type_CASH_IN` .. `type_TRANSFER`.
  - **Xử lý Cold-Start:** khi `history_count == 0` (hoặc `< 3`), đặt `insufficient_history = True`, `time_since_last_txn = -1.0`, `has_history = 0.0`, `amount_deviation = 0.0`, chỉ bật `mask[-1] = 1.0` ở bước giao dịch hiện tại và gắn cảnh báo thiếu lịch sử trong response.

### 3.4. Baseline AI Models & Inference Service (`src/models/`)
- **`src/models/base.py`**: hợp đồng chuẩn `BasePredictor` (`load_artifacts`, `predict`, `get_model_metadata`) và `ModelArtifactError`.
- **`src/models/evaluation.py`**: tính đầy đủ Precision, Recall, F1, PR-AUC, ROC-AUC, confusion matrix (`TP/FP/TN/FN`), fraud prevalence, alert rate; chọn threshold hoàn toàn trên tập validation (`select_threshold_on_validation`); so sánh đồng chuẩn trên cùng test set (`compare_detectors`).
- **`src/models/xgboost_model.py`** (`XGBoostFraudPredictor`):
  - Xử lý mất cân bằng bằng `scale_pos_weight = neg / pos` tính riêng trên tập train (`eval_metric="aucpr"`, `tree_method="hist"`).
  - Chọn threshold trên tập validation theo max F1. Ghi rõ `probability_calibrated: false` trong metadata.
  - Lưu đồng bộ: `xgb_model.joblib`, `feature_schema.json`, `metadata.json`.
- **`src/models/gru_autoencoder.py`** (`GRUAnomalyPredictor` + `GRUSequenceAutoencoderNet`):
  - Kiến trúc PyTorch Encoder GRU (`input=9 → hidden=32 → latent=16`) + Decoder GRU tái tạo chuỗi `seq_len = 8`.
  - Huấn luyện **chỉ trên các chuỗi bình thường (`is_fraud == 0`) của tập train**; `StandardScaler` chỉ fit trên các bước không padding (`mask > 0.5`) của 4 kênh liên tục trong tập normal train.
  - Hàm mất mát masked tách biệt kênh liên tục và phân loại: `0.70 * masked_continuous_mse + 0.30 * masked_categorical_mse`.
  - Chuẩn hóa raw reconstruction error sang `anomaly_score` thuộc `(0, 1)` qua hàm sigmoid đơn điệu tâm tại `raw_error_threshold` (validation) và scale theo IQR/std của lỗi bình thường trên validation (`raw_error == threshold` → `anomaly_score = 0.5`).
  - Lưu đồng bộ: `gru_weights.pt`, `sequence_scaler.joblib`, `feature_schema.json`, `metadata.json`.
- **`src/models/inference.py`** (`HybridModelService`):
  - Load cả XGBoost và GRU một lần duy nhất khi khởi động app, kiểm tra khớp `feature_schema_version` giữa hai mô hình, từ chối suy luận nếu thiếu artifact.

### 3.5. Rule Engine, Risk Assessment Engine & Recommendations (`src/detection/`, `src/recommendations/`)
- **`src/detection/rule_engine.py`**: triển khai 7 luật minh bạch kèm `rule_id`, `severity`, `observed_value`, `baseline_value`, `message_key`, `description`:
  1. `AMOUNT_ABOVE_ACCOUNT_BASELINE` (`HIGH`/`MEDIUM`): số tiền vượt mạnh median/max lịch sử (chỉ kích hoạt khi đủ lịch sử `>= 3`).
  2. `NEW_RECIPIENT` (`MEDIUM`): người nhận chưa từng xuất hiện trong lịch sử tài khoản.
  3. `HIGH_TRANSACTION_FREQUENCY` (`HIGH`/`MEDIUM`): tần suất cao trong 1 giờ (`>= 3`) hoặc 24 giờ (`>= 5`).
  4. `SHORT_INTERVAL_REPEATED_TRANSFERS` (`HIGH`): chuỗi chuyển tiền / rút tiền (`TRANSFER`/`CASH_OUT`) lặp lại trong `<= 1` bước thời gian.
  5. `UNUSUAL_TRANSACTION_TYPE` (`LOW`): loại giao dịch chưa từng thấy ở tài khoản đã có lịch sử.
  6. `LARGE_OUTBOUND_TRANSFER` (`MEDIUM`): `TRANSFER`/`CASH_OUT` có giá trị tuyệt đối `>= 100,000` (hữu ích cả với tài khoản cold-start).
  7. `INSUFFICIENT_HISTORY` (`LOW`, đóng góp điểm `0.0`): cờ thông tin minh bạch khi tài khoản thiếu lịch sử.
- **`src/detection/risk_engine.py`**:
  - Công thức tổng hợp: $\text{risk\_score} = w_{\text{fraud}} \cdot s_{\text{fraud}} + w_{\text{anomaly}} \cdot s_{\text{anomaly}} + w_{\text{rules}} \cdot s_{\text{rules}}$ với $w_1 + w_2 + w_3 = 1$.
  - Hỗ trợ `tune_on_validation()` tìm trọng số và ngưỡng `UNUSUAL` / `HIGH_RISK` bằng grid search trên tập validation, lưu ra `artifacts/risk_config.json`.
- **`src/recommendations/recommendation_engine.py`**:
  - Sinh lý do (`reasons`) gắn trực tiếp với tín hiệu thực sự vượt ngưỡng, khuyến nghị hành động kiểm chứng qua kênh chính thức (`recommendations`) và luôn đính kèm `limitations`.

### 3.6. Database Layer, FastAPI Backend & Streamlit Dashboard (`database/`, `api/`, `dashboard/`)
- **Database (`database/models.py`, `database/connection.py`, `database/repositories/`, `alembic/`):**
  - 5 bảng SQLAlchemy 2.0 đúng `docs/07_data_and_database_design.md`: `accounts`, `transactions`, `account_profiles`, `risk_assessments`, `assessment_reasons` (có PK/FK, composite index trên `(account_id, step)`, `(account_id, created_at)`, tương thích PostgreSQL `JSONB` và SQLite cho dev/test).
  - `AccountRepository.get_prior_transactions_df()` tuyệt đối **không select cột `is_fraud_label`**.
  - Đã cấu hình sẵn `alembic.ini` và `alembic/env.py`.
- **FastAPI Backend (`api/`):**
  - Lifespan khởi tạo DB và load model artifacts 1 lần duy nhất.
  - Middleware giới hạn kích thước payload (`413 PAYLOAD_TOO_LARGE`) và log có cấu trúc (`x-request-id`, `latency_ms`).
  - Chuẩn hóa error contract (`ACCOUNT_NOT_FOUND`, `INVALID_AMOUNT`, `INVALID_TRANSACTION_TYPE`, `MODEL_NOT_READY`, `DATABASE_ERROR`) và `extra="forbid"` ngăn client gửi trường `isFraud`.
  - 6 endpoints hoạt động:
    - `GET /health`
    - `POST /api/v1/transactions/evaluate`
    - `GET /api/v1/accounts`
    - `GET /api/v1/accounts/{account_id}/profile`
    - `GET /api/v1/accounts/{account_id}/assessments`
    - `GET /api/v1/accounts/{account_id}/transactions`
- **Streamlit Dashboard (`dashboard/app.py`):**
  - Giao diện 3 tab (**Account Profile**, **Evaluate Transaction**, **Assessment History**) + sidebar hiển thị trạng thái API/DB/Models và bộ chọn tài khoản synthetic. Giao tiếp 100% qua REST API, không chứa logic mô hình.

### 3.7. Scripts, Notebooks & Docker Packaging
- **CLI Scripts (`scripts/`):**
  - `scripts/generate_synthetic_paysim.py`: tạo bộ dữ liệu synthetic chuẩn 11 cột PaySim theo cấu trúc hành vi đa tài khoản.
  - `scripts/train_baseline.py`: pipeline end-to-end (load → clean → temporal split → extract features → train XGBoost & GRU → tune risk fusion → compare 4 detectors on test → lưu artifacts & xuất `reports/model_evaluation.md`).
  - `scripts/seed_demo_db.py`: nạp tài khoản synthetic mẫu (gồm cả 1 tài khoản cold-start `C_COLDSTART_0001`) vào DB.
- **Notebooks (`notebooks/`):** `01_eda.ipynb`, `02_behavioral_analysis.ipynb`, `03_xgboost_training.ipynb`, `04_gru_autoencoder.ipynb` đều đã import trực tiếp từ `src/` và tự phát hiện `data/raw/paysim.csv` (fallback về synthetic smoke nếu chưa có).
- **Docker (`Dockerfile`, `docker-compose.yml`, `.dockerignore`):** đóng gói hoàn chỉnh 3 service `db` (`postgres:16-alpine` có healthcheck), `api` (`uvicorn :8000`) và `dashboard` (`streamlit :8501`).

---

## 4. Kết Quả Smoke Baseline & Đo Độ Trễ Thực Tế

> [!WARNING]
> Các kết quả mô hình dưới đây chạy trên **`data/processed/synthetic_paysim_smoke.csv`** (SHA-256 prefix: `6909fcefafba2491`, 5,166 giao dịch, 160 tài khoản, 174 ca fraud = 3.37%, chạy tổng thời gian `5.03s` trên CPU) để xác minh kỹ thuật toàn bộ pipeline. **Không dùng để thay thế kết quả đánh giá trên PaySim gốc.**

### 4.1. Phân chia Temporal Split (không chồng lấn `step`)

| Split | Số dòng | Phạm vi `step` | Ca Fraud (Positive) | Prevalence |
|---|---:|---|---:|---:|
| `train` | 3,626 | 1 – 254 | 119 | 3.28% |
| `val` | 779 | 255 – 308 | 30 | 3.85% |
| `test` | 761 | 309 – 360 | 25 | 3.29% |

### 4.2. So sánh 4 Detector trên Holdout Test Split (`reports/model_evaluation.md`)

| Detector | Val Threshold | Precision | Recall | F1-score | PR-AUC | ROC-AUC | TP | FP | FN | Alert Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `xgboost_only` | 0.4270 | 0.9615 | 1.0000 | 0.9804 | 1.0000 | 1.0000 | 25 | 1 | 0 | 3.42% |
| `gru_autoencoder_only` | 0.5000 | 0.1770 | 0.8000 | 0.2899 | 0.2942 | 0.8847 | 20 | 93 | 5 | 14.85% |
| `rules_only` | 0.6000 | 0.8800 | 0.8800 | 0.8800 | 0.9241 | 0.9923 | 22 | 3 | 3 | 3.29% |
| `hybrid_risk_engine` | 0.4285 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 25 | 0 | 0 | 3.29% |

**Nhận xét trung thực về kết quả smoke baseline:**
- Trọng số Risk Fusion được chọn từ Validation Grid Search: `w_fraud = 0.50`, `w_anomaly = 0.20`, `w_rules = 0.30`; ngưỡng `UNUSUAL >= 0.2786`, `HIGH_RISK >= 0.4285`.
- `gru_autoencoder_only` học không giám sát trên 3,507 chuỗi bình thường (loss giảm đều từ `0.7641` → `0.4342` sau 12 epochs), đạt Recall `0.800` nhưng Precision thấp (`0.177`, 93 FP). Điều này minh họa đúng lý thuyết trong `docs/01_problem_statement_and_scope.md`: **anomaly không đồng nghĩa với fraud** — nhiều chuỗi hợp lệ nhưng biến động vẫn có lỗi tái tạo cao.
- Việc `xgboost_only` và `hybrid_risk_engine` đạt điểm rất cao trên dữ liệu smoke là do kịch bản giả lập có tín hiệu tách biệt rõ; trên PaySim gốc (`6.3M` dòng, fraud ~`0.13%`), độ khó và đánh đổi Precision/Recall sẽ thực tế hơn nhiều.

### 4.3. Kết quả đo độ trễ API End-to-End (30 requests liên tiếp)
Chạy trên local CPU với đầy đủ pipeline (truy vấn DB lịch sử + trích xuất 23 tabular features & chuỗi GRU + inference XGBoost + inference PyTorch GRU + Rule Engine + Risk Engine + Recommendation Engine + lưu DB):
- **Median latency (p50):** `18.73 ms`
- **p95 latency:** `20.31 ms`
- **Min / Max:** `16.86 ms` / `44.83 ms`

---

## 5. Kết Quả Kiểm Thử Tự Động (`pytest`)

Toàn bộ bộ kiểm thử đã chạy thành công: **`25 passed, 0 failed in 3.50s`**.

| Nhóm kiểm thử | File test | Số test | Nội dung kiểm chứng |
|---|---|---:|---|
| Unit — Data | `tests/unit/test_data_pipeline.py` | 5 | Validate schema CSV, SHA-256 report, chặn cột thiếu/amount âm/type lạ, loại cột leakage, temporal split không trùng step. |
| Unit — Features & Anti-Leakage | `tests/unit/test_behavioral_features.py` | 8 | Cold-start, lịch sử rỗng/1 giao dịch, người nhận cũ/mới, cùng step, amount=0/âm, đúng biên rolling 1h/24h/7d, **chứng minh không rò rỉ dữ liệu tương lai**, **khớp tuyệt đối batch vs online**, chặn cột cấm trong schema. |
| Unit — Rules, Risk & Recs | `tests/unit/test_rules_and_risk.py` | 4 | Kích hoạt đúng các rule trên giao dịch bất thường, cold-start không thổi phồng `rule_score`, validate tổng trọng số & 3 mức risk, đảm bảo wording không chứa `"confirmed fraud"`/`"auto-blocked"`. |
| Unit — Models | `tests/unit/test_models.py` | 2 | Train → save → reload → predict cho cả XGBoost & GRU (shape, giá trị hữu hạn `[0,1]`), fail-fast khi sai thứ tự cột, báo lỗi rõ khi thiếu artifact. |
| Integration — API | `tests/integration/test_api.py` | 5 | `GET /health`, `POST /evaluate` + lưu & truy vấn lại lịch sử, tài khoản cold-start, lỗi `404 ACCOUNT_NOT_FOUND` / `422 INVALID_AMOUNT` / `422 INVALID_TRANSACTION_TYPE` / chặn `isFraud`, lỗi `503 MODEL_NOT_READY` khi thiếu model. |
| End-to-End | `tests/e2e/test_end_to_end.py` | 1 | Kịch bản trọn vẹn: seed DB → lấy profile → đánh giá giao dịch bình thường vs bất thường → kiểm chứng tăng điểm rủi ro & lưu đầy đủ lịch sử DB. |

### Lỗi phát hiện & đã sửa ngay trong quá trình kiểm thử
- Ở lần chạy `pytest` đầu tiên (`24 passed, 1 failed`), `test_validation_and_error_cases` phát hiện `RequestValidationError` trong Pydantic v2 chứa đối tượng `ValueError` bên trong `ctx`, gây `TypeError: Object of type ValueError is not JSON serializable` tại exception handler của `api/main.py`.
- **Khắc phục:** chuẩn hóa `safe_errors` chỉ gồm chuỗi `loc`, `msg`, `type` trong `api/main.py`, chạy lại `pytest` đạt **25/25 PASSED**.
- Ngoài ra đã kiểm tra biên dịch cú pháp (`py_compile`) cho `dashboard/app.py`, `alembic/env.py`, toàn bộ `scripts/*.py` và xác thực JSON hợp lệ cho cả 4 file `.ipynb`.

---

## 6. Artifacts & Dữ Liệu Demo Đã Tạo Sẵn

- `artifacts/ml/`: `xgb_model.joblib`, `feature_schema.json`, `metadata.json`
- `artifacts/dl/`: `gru_weights.pt`, `sequence_scaler.joblib`, `feature_schema.json`, `metadata.json`
- `artifacts/risk_config.json` và `artifacts/training_summary.json`
- `data/processed/synthetic_paysim_smoke.csv`: dữ liệu smoke 5,166 dòng chuẩn PaySim
- `data/processed/fraud_detection.db`: cơ sở dữ liệu SQLite demo cục bộ đã seed sẵn **16 tài khoản synthetic** (15 tài khoản có lịch sử + 1 tài khoản cold-start `C_COLDSTART_0001`) và **671 giao dịch lịch sử** để có thể bật API + Dashboard chạy demo ngay.

---

## 7. Hướng Dẫn Khởi Chạy & Lộ Trình Bước Tiếp Theo

### Khởi chạy demo local ngay lập tức
```powershell
cd "D:\Tai\Projects\AI-Powered Fraud Detection System\AI-Financial-Fraud-Detection"
.\.venv\Scripts\Activate.ps1

# Terminal 1: FastAPI (Swagger UI tại http://localhost:8000/docs)
uvicorn api.main:app --reload

# Terminal 2: Streamlit Dashboard (http://localhost:8501)
streamlit run dashboard/app.py
```

### Lộ trình khi tích hợp dữ liệu PaySim gốc từ Kaggle
1. **Tải dataset thật:** Đăng nhập Kaggle, tải `paysim1` và đặt CSV vào `data/raw/paysim.csv` (không commit lên Git).
2. **Chạy EDA & phân tích hành vi thật:** Mở `notebooks/01_eda.ipynb` và `notebooks/02_behavioral_analysis.ipynb` bằng kernel `.venv` để khảo sát phân bố `step`, `type`, `amount`, fraud prevalence thực tế (~0.13%) và kiểm tra lại ranh giới temporal split.
3. **Huấn luyện lại toàn bộ Baseline trên PaySim thật:**
   ```powershell
   python scripts/train_baseline.py --input data/raw/paysim.csv --dataset-label paysim_v1 --nrows 500000
   ```
   *(Có thể bắt đầu với `--nrows 500000` để tinh chỉnh nhanh trên máy cá nhân trước khi chạy toàn bộ 6.3M dòng).*
4. **Phân tích lỗi & nâng cấp mô hình:**
   - Bổ sung error analysis (False Positives / False Negatives, cold-start accounts, rare transaction types) vào `reports/model_evaluation.md`.
   - Cân nhắc thêm probability calibration (Platt/Isotonic) nếu muốn diễn giải `fraud_score` như xác suất, và SHAP explanation cho XGBoost.
5. **Chạy thử với PostgreSQL & Docker Compose:** Chạy `docker compose up --build`, kiểm tra Alembic migration (`alembic revision --autogenerate` & `alembic upgrade head`), và cập nhật `docs/decision_log.md` nếu có thay đổi kiến trúc.
6. **Khởi tạo Git Repository:** Chạy `git init` trong `AI-Financial-Fraud-Detection/` theo đúng quy ước `docs/15_git_workflow.md` (`.gitignore` đã chặn sẵn `.venv/`, `.env`, `data/raw/*`, `data/processed/*`).
