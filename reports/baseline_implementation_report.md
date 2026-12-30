# Báo Cáo Chi Tiết Triển Khai Khung Sườn & Baseline Dự Án

**Dự án:** AI-Powered Financial Fraud Detection & Behavioral Anomaly Analysis  
**Cấu trúc Repository:** Full-Stack Monorepo (`backend/` + `frontend/` ở thư mục gốc)  
**Phiên bản hiện tại:** `v0.3.0` (`model_version = v1.0.0-baseline`, `feature_schema_version = 1.0.0`)  
**Cập nhật lần cuối:** 30/12/2026  

> [!IMPORTANT]
> **Quy ước trạng thái trung thực (theo `README.md` & `docs/14_risks_and_limitations.md`):**
> - **Kiến trúc `backend/` + `frontend/`, pipeline chống leakage, baseline models, FastAPI, PostgreSQL/SQLAlchemy, Mobile-First Web App ưu tiên 6 đồ thị Recharts, Docker Compose 1-lệnh & bộ kiểm thử 25 cases:** `IMPLEMENTED` → `TESTED` → `VERIFIED` (trên dữ liệu synthetic smoke chuẩn schema PaySim).
> - **Huấn luyện & benchmark đầy đủ trên dữ liệu PaySim gốc từ Kaggle (`data/raw/paysim.csv`):** `IN PROGRESS / PENDING` — file `data/raw/paysim.csv` (~493 MB) đã được đặt vào máy; các chỉ số mô hình ở Mục 4 bên dưới là kết quả chạy kiểm chứng kỹ thuật trên tập synthetic smoke, **không** dùng thay cho kết quả benchmark trên PaySim gốc.

---

## 1. Tổng Quan Kiến Trúc & Cấu Trúc Thư Mục

Hệ thống được tổ chức theo mô hình **Modular Monolith** tách biệt rõ **2 khối độc lập `backend/` và `frontend/`** ngay tại thư mục gốc (`docs/04_system_architecture.md`, `docs/10_repository_structure.md`, `docs/decision_log.md`):

```mermaid
flowchart TD
    U["Người dùng / Chuyên viên phân tích"] --> UI["Mobile-First Web App (frontend/ — React + Vite + Recharts)"]
    UI -->|"HTTP JSON (Nginx proxy / CORS)"| API["FastAPI Backend (backend/api/main.py)"]
    API --> VALID["Pydantic v2 Validation (extra=forbid)"]
    VALID --> SVC["TransactionEvaluationService"]
    SVC --> DBREAD["AccountRepository (History <= step, No Label)"]
    DBREAD --> FE["BehavioralFeatureExtractor (AccountRollingState)"]
    FE --> XGB["XGBoostFraudPredictor (23 Tabular Features)"]
    FE --> GRU["GRUAnomalyPredictor (Sequence 8 x 9)"]
    FE --> RULE["RuleEngine (7 Interpretable Rules)"]
    XGB --> RISK["RiskAssessmentEngine (Weighted Fusion)"]
    GRU --> RISK
    RULE --> RISK
    RISK --> REC["RecommendationEngine (Human-in-the-Loop Templates)"]
    REC --> DBWRITE["PostgreSQL 16 / SQLite (5 ORM Tables)"]
    REC --> API
    API --> UI
```

```text
AI-Powered Fraud Detection System/
├── backend/                  # Toàn bộ Backend & lõi AI/ML (Python)
│   ├── api/                  # FastAPI routes, schemas, services, dependencies
│   ├── database/             # SQLAlchemy 2.0 ORM, connection, repositories
│   ├── src/                  # Lõi AI/ML (common/, data/, behavioral/, models/, detection/, recommendations/)
│   ├── alembic/              # Database migrations + alembic.ini
│   ├── Dockerfile
│   ├── requirements.txt
│   └── requirements-docker.txt
├── frontend/                 # Mobile-First Web App / PWA (React 19 + TS + Vite + Tailwind v4 + Recharts)
│   ├── src/                  # 4 màn hình, 6 đồ thị tương tác, BottomSheet, RiskGauge, API client
│   ├── public/               # PWA manifest.json
│   ├── Dockerfile
│   └── nginx.conf
├── scripts/                  # CLI: generate_synthetic_paysim, train_baseline, seed_demo_db, docker_entrypoint
├── notebooks/                # 01_eda.ipynb → 04_gru_autoencoder.ipynb
├── tests/                    # 25 automated tests (unit/, integration/, e2e/)
├── data/                     # raw/paysim.csv, processed/
├── artifacts/                # ml/, dl/, risk_config.json, training_summary.json
├── docs/                     # Bộ tài liệu thiết kế & decision_log.md
├── reports/                  # Báo cáo triển khai, đánh giá mô hình & kiểm toán leakage
├── docker-compose.yml        # Chạy trọn bộ db + api + frontend bằng 1 lệnh
├── pyproject.toml            # Cấu hình pytest (pythonpath = ["backend", "."]) & ruff
└── README.md
```

### Nguyên tắc cốt lõi được cưỡng chế bằng mã nguồn & test
1. **Chống Data Leakage tuyệt đối:** Không đọc nhãn `isFraud`, cờ `isFlaggedFraud`, hay các cột số dư hậu nghiệm (`newbalanceOrig`, `newbalanceDest`). Loại bỏ luôn `oldbalanceOrg`, `oldbalanceDest` khỏi tập feature mặc định v1.0.
2. **Đồng nhất Training – Inference (Zero Skew):** Cả pipeline huấn luyện batch và suy luận single-transaction trong API đều chạy qua cùng một máy trạng thái `AccountRollingState`.
3. **Không sinh điểm giả (Fail Loudly):** Nếu thiếu artifact mô hình, `GET /health` trả `"status": "degraded"` và `POST /api/v1/transactions/evaluate` trả HTTP `503 MODEL_NOT_READY`.
4. **Sử dụng có trách nhiệm (Human-in-the-Loop):** Chỉ có 3 mức rủi ro (`NORMAL`, `UNUSUAL`, `HIGH_RISK`), tuyệt đối không tự gán nhãn `CONFIRMED_FRAUD`, không tự khóa tài khoản/hủy giao dịch, và luôn đính kèm danh sách giới hạn (`limitations`).

---

## 2. Môi Trường Thực Thi Đã Thiết Lập

- **Backend Virtual Environment:** `.venv` tạo từ `Python 3.11.9` tại thư mục gốc (đã tái tạo đầy đủ 57 console launchers trong `.venv/Scripts/`).
- **Frontend Runtime:** `Node.js v24.18.0` / `npm 11.16.0` trong `frontend/`.

| Nhóm | Thư viện & Phiên bản chính |
|---|---|
| Core Scientific / ML | `numpy 2.4.6`, `pandas 3.1.2`, `scikit-learn 1.9.1`, `scipy 1.17.1`, `xgboost 3.2.0`, `joblib 1.6.0` |
| Deep Learning | `torch 2.16.0+cpu` |
| Backend & Validation | `fastapi 0.168.5`, `uvicorn 0.58.0`, `pydantic 2.14.4`, `httpx 0.29.0` |
| Database & Migrations | `sqlalchemy 2.1.10`, `psycopg 3.3.11` (`psycopg-binary`), `alembic 1.20.1` |
| Frontend Mobile App | `react 19.1`, `typescript 5.8`, `vite 6.4`, `tailwindcss 4.1`, `recharts`, `lucide-react` |
| Notebooks & Testing | `matplotlib 3.11.2`, `seaborn 0.13.2`, `jupyterlab 4.7.0`, `pytest 9.2.0`, `python-dotenv 1.2.5` |

---

## 3. Chi Tiết Từng Phân Hệ Đã Xây Dựng

### 3.1. Cấu hình & Structured Logging (`backend/src/common/`)
- **`backend/src/common/config.py`**:
  - `PROJECT_ROOT = Path(__file__).resolve().parents[3]` tự động trỏ đúng về thư mục gốc cả khi chạy local lẫn trong Docker (`/app`).
  - Nạp `Settings` từ `.env` / biến môi trường (`DATABASE_URL`, `DATA_DIR`, `MODEL_ARTIFACT_DIR`, `LOG_LEVEL`, `SEQUENCE_LENGTH`, `FEATURE_SCHEMA_VERSION`, `max_payload_bytes=65536`).
  - Định nghĩa bất biến `ALLOWED_TRANSACTION_TYPES`, `PROHIBITED_INFERENCE_COLUMNS`, `AUDITED_EXCLUDED_BALANCE_COLUMNS`.
- **`backend/src/common/logging_config.py`**:
  - `StructuredJsonFormatter` xuất log dạng JSON 1 dòng chuẩn hóa kèm `timestamp`, `level`, `logger`, `message` và ngữ cảnh (`request_id`, `latency_ms`, `status_code`), không log credentials/payload nhạy cảm.

### 3.2. Data Pipeline & Temporal Split (`backend/src/data/`)
- **`backend/src/data/loader.py`**: kiểm tra đủ 11 cột PaySim, nulls, miền giá trị hợp lệ và tính **SHA-256 checksum** (`DatasetIntegrityReport`) đảm bảo tính tái lập.
- **`backend/src/data/preprocessing.py`**: `clean_transactions()` chuẩn hóa tên cột, **loại bỏ hoàn toàn các cột leakage/balance** và sắp xếp ổn định theo `(step, _source_row_idx)`; `temporal_train_val_test_split()` cắt 70%/15%/15% theo ranh giới `step` nguyên vẹn không chồng lấn.
- **`reports/leakage_audit.md`**: kiểm toán chi tiết từng cột PaySim và cơ chế chặn leakage.

### 3.3. Behavioral Profiling & Past-Only Feature Engineering (`backend/src/behavioral/`)
- **`backend/src/behavioral/schema.py`**: `FeatureSchema` v`1.0.0` khóa cứng thứ tự **23 tabular features** và **9 sequence features** (`seq_len = 8`).
- **`backend/src/behavioral/profiler.py`**: `AccountProfiler` & `AccountProfile` thống kê hành vi quá khứ tại thời điểm `as_of_step` (median/p90/max/mean/std, log-IQR, phân bố loại GD, top 5 người nhận, khoảng cách giờ trung bình, hoạt động 24h và cờ `insufficient_history`).
- **`backend/src/behavioral/feature_extractor.py`**: triển khai máy trạng thái **`AccountRollingState`** ($O(N)$ bằng `deque`) cho 3 cửa sổ trượt 1h ($\le 1$), 24h ($\le 24$), 7d ($\le 168$), dùng chung 100% giữa training batch và API single-transaction inference, có xử lý Cold-start minh bạch.

### 3.4. Baseline AI Models & Inference Service (`backend/src/models/`)
- **`backend/src/models/base.py`**: hợp đồng `BasePredictor` & ngoại lệ `ModelArtifactError`.
- **`backend/src/models/evaluation.py`**: Precision, Recall, F1, PR-AUC, ROC-AUC, Confusion Matrix, chọn threshold hoàn toàn trên validation (`select_threshold_on_validation`) và so sánh đồng chuẩn (`compare_detectors`).
- **`backend/src/models/xgboost_model.py`**: `scale_pos_weight` tính trên tập train, `eval_metric="aucpr"`, chọn threshold trên validation, lưu đồng bộ `xgb_model.joblib`, `feature_schema.json`, `metadata.json` (`probability_calibrated: false`).
- **`backend/src/models/gru_autoencoder.py`**: mạng PyTorch Encoder-Decoder GRU (`9 → 32 → 16 → 32 → 9`), huấn luyện **chỉ trên chuỗi bình thường (`is_fraud == 0`) của train**, `StandardScaler` fit chỉ trên các bước không padding của 4 kênh liên tục, hàm lỗi `0.70 * masked_continuous_mse + 0.30 * masked_categorical_mse`, chuẩn hóa `anomaly_score ∈ (0, 1)` theo ngưỡng validation.
- **`backend/src/models/inference.py`**: `HybridModelService` nạp cả 2 mô hình 1 lần khi khởi động server, kiểm tra khớp `feature_schema_version`, báo lỗi rõ nếu thiếu artifact.

### 3.5. Rule Engine, Risk Assessment Engine & Recommendations (`backend/src/detection/`, `backend/src/recommendations/`)
- **`backend/src/detection/rule_engine.py`**: 7 luật minh bạch (`AMOUNT_ABOVE_ACCOUNT_BASELINE`, `NEW_RECIPIENT`, `HIGH_TRANSACTION_FREQUENCY`, `SHORT_INTERVAL_REPEATED_TRANSFERS`, `UNUSUAL_TRANSACTION_TYPE`, `LARGE_OUTBOUND_TRANSFER`, và cờ thông tin `INSUFFICIENT_HISTORY` có trọng số `0.0`).
- **`backend/src/detection/risk_engine.py`**: công thức tổng hợp $\text{risk\_score} = w_{\text{fraud}} s_{\text{fraud}} + w_{\text{anomaly}} s_{\text{anomaly}} + w_{\text{rules}} s_{\text{rules}}$ với grid search trên validation (`tune_on_validation`), phân loại `NORMAL` / `UNUSUAL` / `HIGH_RISK`.
- **`backend/src/recommendations/recommendation_engine.py`**: sinh lý do gắn đúng tín hiệu vượt ngưỡng, khuyến nghị con người xác minh và danh sách giới hạn chuẩn.

### 3.6. Database Layer & FastAPI Backend (`backend/database/`, `backend/api/`)
- **Database (`backend/database/`, `backend/alembic/`):** 5 bảng SQLAlchemy 2.0 (`accounts`, `transactions`, `account_profiles`, `risk_assessments`, `assessment_reasons`), hỗ trợ PostgreSQL `JSONB` và SQLite local. `AccountRepository.get_prior_transactions_df()` tuyệt đối không đọc cột `is_fraud_label`.
- **FastAPI (`backend/api/`):** lifespan nạp model 1 lần, bật `CORSMiddleware`, middleware giới hạn kích thước payload (`413`) & structured logging, Pydantic `extra="forbid"` chặn gửi `isFraud`, cung cấp 6 endpoints:
  - `GET /health`
  - `POST /api/v1/transactions/evaluate`
  - `GET /api/v1/accounts`
  - `GET /api/v1/accounts/{account_id}/profile`
  - `GET /api/v1/accounts/{account_id}/assessments`
  - `GET /api/v1/accounts/{account_id}/transactions`

### 3.7. Mobile-First Frontend Ưu Tiên Đồ Thị (`frontend/`)
Thay thế hoàn toàn Streamlit (Decision Log `D-007`) bằng **React 19 + TypeScript + Vite + Tailwind CSS v4 + Recharts** (100% tiếng Việt, PWA-ready, hoàn toàn tách biệt khỏi logic mô hình):
- **Khung Mobile App:** thanh điều hướng 4 tab cố định dưới đáy (`Tổng quan`, `Kiểm tra`, `Đồ thị`, `Cảnh báo`), nút chuyển nhanh **Điện thoại / Mở rộng (2 cột)** trên màn hình máy tính, cùng **Bottom Sheet** chọn tài khoản giả lập (có tìm kiếm + gắn nhãn `Cold-start`) và xem trạng thái sống `/health`.
- **6 đồ thị mô tả tương tác (`frontend/src/components/charts/`):**
  1. `SpendingTimelineChart.tsx`: Area Chart dòng tiền theo thời gian + đường nền Median & P90 + đánh dấu điểm đột biến + nút chuyển thang Tuyến tính / Log10.
  2. `TxTypeDonutChart.tsx`: Donut Chart cơ cấu loại giao dịch kèm tỷ trọng `%`, số lượng và tổng tiền.
  3. `HourlyActivityChart.tsx`: Bar Chart phân bố khung giờ hoạt động `0h–23h` (đánh dấu giờ cao điểm & khung đêm).
  4. `AmountDistributionChart.tsx`: Log-scale Histogram 5 khoảng phân bố độ lớn số tiền.
  5. `RecipientsBarChart.tsx`: Horizontal Bar Chart top 5 người nhận thường xuyên.
  6. `SignalRadarChart.tsx` & `RiskTrendChart.tsx`: Radar 5 trục cho kết quả đánh giá mới và Line Chart xu hướng `Risk / XGBoost / GRU / Rules` qua các lần đánh giá.

### 3.8. Scripts, Notebooks & Docker Compose 1-Lệnh
- **CLI Scripts (`scripts/`):** `generate_synthetic_paysim.py`, `train_baseline.py`, `seed_demo_db.py`, và `docker_entrypoint.py` (tự chờ PostgreSQL, tạo bảng, kiểm tra/huấn luyện artifact nếu thiếu và tự seed 16 tài khoản / 671 giao dịch khi DB trống — idempotent).
- **Notebooks (`notebooks/`):** `01_eda.ipynb` → `04_gru_autoencoder.ipynb` import trực tiếp từ `backend/src/`.
- **Docker (`backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`):** 3 container `fraud_detection_db` (PostgreSQL 16), `fraud_detection_api` (FastAPI + ML/DL `:8000`) và `fraud_detection_frontend` (Nginx + React build `:3000`, proxy `/api` và `/health`).

---

## 4. Kết Quả Smoke Baseline & Đo Độ Trễ Thực Tế

> [!WARNING]
> Các kết quả mô hình dưới đây chạy trên **`data/processed/synthetic_paysim_smoke.csv`** (SHA-256 prefix: `6909fcefafba2491`, 5,166 giao dịch, 160 tài khoản, 174 ca fraud = 3.37%, tổng thời gian `5.03s` trên CPU) nhằm kiểm chứng kỹ thuật toàn bộ pipeline. **Không dùng thay cho benchmark trên PaySim gốc.**

### 4.1. Temporal Split (không chồng lấn `step`)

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

- Trọng số Risk Fusion chọn trên Validation: `w_fraud = 0.50`, `w_anomaly = 0.20`, `w_rules = 0.30`; ngưỡng `UNUSUAL >= 0.2786`, `HIGH_RISK >= 0.4285`.
- `gru_autoencoder_only` cho thấy rõ nguyên lý: **anomaly không đồng nghĩa với fraud** (Recall `0.800` nhưng Precision `0.177` do nhiều chuỗi hợp lệ vẫn lệch mẫu).

### 4.3. Độ trễ API End-to-End (30 requests liên tiếp trên CPU)
- **Median latency (p50):** `18.73 ms` | **p95:** `20.31 ms` | **Min / Max:** `16.86 ms` / `44.83 ms`.

---

## 5. Kết Quả Kiểm Thử Tự Động

- **Backend `pytest` (chạy trực tiếp từ gốc nhờ `pyproject.toml`):** **25/25 PASSED** (`5.73s`):
  - Unit Data (`5`), Unit Behavioral Features & Anti-Leakage & Batch/Online Parity (`8`), Unit Rules/Risk/Recommendations (`4`), Unit Models (`2`), Integration API (`5`), End-to-End (`1`).
- **Frontend Production Build (`npm --prefix frontend run build`):** `tsc --noEmit` **0 lỗi**, `vite build` đóng gói hoàn chỉnh 6 biểu đồ Recharts và 4 màn hình Mobile App.
- **Lỗi đã phát hiện & khắc phục:** lỗi Pydantic v2 serialize `ValueError` trong exception handler của `backend/api/main.py`; lỗi launcher `.venv/Scripts/*.exe` sau khi chuyển thư mục gốc (đã tái tạo 57 launcher sạch bằng `distlib`); lỗi xung đột port `5173` trên Docker (đổi port Docker frontend sang `3000`).

---

## 6. Hướng Dẫn Khởi Chạy & Lộ Trình Kế Tiếp

### Khởi chạy nhanh bằng Docker Compose (1 lệnh)
```powershell
cd "D:\Tai\Projects\AI-Powered Fraud Detection System"
docker compose up --build -d
# Giao diện Mobile App: http://localhost:3000
# API Swagger Docs:     http://localhost:8000/docs
```

### Khởi chạy chế độ phát triển local
```powershell
# Terminal 1 — FastAPI Backend
.\.venv\Scripts\uvicorn.exe api.main:app --app-dir backend --reload

# Terminal 2 — Mobile-First Frontend (http://localhost:5173)
cd frontend
npm run dev
```

### Lộ trình tiếp theo trên dữ liệu PaySim thật (`data/raw/paysim.csv`)
1. Chạy `notebooks/01_eda.ipynb` và `02_behavioral_analysis.ipynb` trên `data/raw/paysim.csv` để chốt phân bố thật và biên temporal split.
2. Huấn luyện lại baseline trên PaySim thật:
   ```powershell
   .\.venv\Scripts\python.exe scripts/train_baseline.py --input data/raw/paysim.csv --dataset-label paysim_v1 --nrows 500000
   ```
3. Bổ sung **Error Analysis (FP/FN)**, vẽ biểu đồ PR-Curve / Confusion Matrix vào `reports/figures/`, cân nhắc **SHAP** cho XGBoost và **Probability Calibration**.
4. Tạo migration Alembic đầu tiên cho PostgreSQL và cập nhật số liệu PaySim thật vào `README.md` trước khi gắn tag `v1.0.0`.
