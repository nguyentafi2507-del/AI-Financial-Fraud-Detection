# AI-Powered Financial Fraud Detection & Behavioral Anomaly Analysis

**FraudShield Analyst Workbench** — Hệ thống nội bộ hỗ trợ **Chuyên viên phân tích rủi ro ngân hàng** phát hiện giao dịch bất thường, giải thích nguyên nhân trực quan bằng **TreeSHAP**, quản lý **Hàng đợi cảnh báo (Alert Triage Queue)** và lưu **Nhật ký quyết định kiểm toán (Audit Trail)** minh bạch.

> **Trạng thái hiện tại:** **v2.1.0 — INTERNAL BANK ANALYST WORKBENCH (Full PaySim 6.36M Benchmarked)**  
> - **Lõi AI & Feature Engineering `v2.0`:** 37 đặc trưng bảng + chuỗi `8×13`, chống data leakage tuyệt đối, đã huấn luyện và benchmark chính thức trên toàn bộ **6,362,620 giao dịch PaySim thật** (`F1 = 0.9985`, `Recall = 99.78%`, `Precision = 99.93%`).  
> - **Giải thích AI & Chỉ số nghiệp vụ:** Tích hợp **Exact TreeSHAP** (giải thích từng yếu tố đẩy điểm rủi ro tăng/giảm bằng tiếng Việt) và **Business Metrics** (`Fraud Amount Recall`, `Precision@Top-K`).  
> - **Quy trình nghiệp vụ Ngân hàng (Human-in-the-Loop):** Tự động tạo hồ sơ cảnh báo cho giao dịch `UNUSUAL`/`HIGH_RISK`, chống trùng lặp giao dịch (`idempotency`), khóa xung đột phiên bản (`optimistic locking 409`), nhật ký quyết định append-only (`SUSPICIOUS` / `FALSE_ALARM` / `NEEDS_REVIEW`), lịch sử 2 phía Người gửi – Người nhận và xác thực nội bộ bằng token ký HMAC-SHA256.  
> - **Giao diện Workbench tiếng Việt:** Thanh điều hướng 4 tab cố định luôn hiển thị trên đầu (`Hàng đợi cảnh báo`, `Kiểm tra GD`, `Hồ sơ & Đồ thị`, `Lịch sử chấm điểm`), hỗ trợ 1 chạm vào vai trò mẫu (`Chuyên viên` / `Trưởng nhóm`) và giữ đầy đủ tài khoản khách hàng mẫu để kiểm thử.  
> - **Chất lượng kỹ thuật:** **36/36 `pytest` PASS** (bao gồm kiểm chứng khớp 1.000 dòng batch vs online và khớp lịch sử DB `old_balance_org`), **0 lỗi TypeScript/Vite build**, chạy trọn bộ 1 lệnh **Docker Compose**.

> **Nguyên tắc sử dụng có trách nhiệm:** Hệ thống chỉ đóng vai trò **công cụ hỗ trợ ra quyết định (Decision Support)** cho chuyên viên ngân hàng. Điểm rủi ro không phải kết luận pháp lý xác nhận gian lận (`CONFIRMED_FRAUD` bị chặn cứng ở tầng validation); hệ thống không tự động khóa tài khoản, hủy giao dịch hoặc hoàn tiền.

---

## 1. Kiến trúc hệ thống (Modular Monolith)

```mermaid
flowchart TD
    A[Chuyên viên Rủi ro Ngân hàng] --> UI[Analyst Workbench UI - React + Vite + Recharts]
    UI -->|Bearer Token + JSON| API[FastAPI Backend]
    API --> AUTH[Analyst Auth - HMAC Token + PBKDF2]
    API --> VALID[Pydantic Validation + Idempotency]
    VALID --> FE[Past-Only Behavioral Feature Extractor - 37 + 8x13]
    FE --> XGB[XGBoost Fraud Classifier + Exact TreeSHAP]
    FE --> GRU[GRU Sequence Autoencoder]
    FE --> RULE[Interpretable Rule Engine - 8 Rules]
    XGB --> RISK[Hybrid Risk Assessment Engine]
    GRU --> RISK
    RULE --> RISK
    RISK --> REC[Recommendation Engine]
    RISK --> ALERT[Alert Triage Queue & Append-Only Decisions]
    REC --> DB[(PostgreSQL / SQLite - 8 Tables + Alembic)]
    ALERT --> DB
    ALERT --> API
    API --> UI
```

## 2. Cấu trúc thư mục (Backend / Frontend tách biệt)

- `backend/`: Toàn bộ Backend & lõi AI/ML viết bằng Python:
  - `backend/api/`: FastAPI (`main.py`, `routes/` gồm `health`, `auth`, `alerts`, `transactions`, `accounts`; `schemas/`; `services/evaluation_service.py`).
  - `backend/database/`: SQLAlchemy 2.0 ORM (`models.py` với 8 bảng), `connection.py`, `repositories/` (`account_repository.py`, `assessment_repository.py`, `alert_repository.py`).
  - `backend/src/`: Lõi AI & nghiệp vụ (`common/`, `data/`, `behavioral/`, `models/` gồm `xgboost_model.py`, `gru_autoencoder.py`, `explainer.py`, `evaluation.py`, `error_analysis.py`, `inference.py`; `detection/`, `recommendations/`).
  - `backend/alembic/` & `backend/alembic/versions/0001_initial_fraud_schema.py`: Migration quản lý lược đồ DB.
  - `backend/Dockerfile`, `backend/requirements.txt`, `backend/requirements-docker.txt`.
- `frontend/`: Giao diện **FraudShield Analyst Workbench** (React + TypeScript + Vite + Tailwind CSS + Recharts, 100% tiếng Việt, có `frontend/Dockerfile` + `nginx.conf`).
- `scripts/`: CLI vận hành (`generate_synthetic_paysim.py`, `train_baseline.py`, `evaluate_and_analyze.py`, `seed_demo_db.py`, `docker_entrypoint.py`).
- `notebooks/`: Nghiên cứu, EDA & Kaggle Full Training (`01_eda.ipynb` → `05_kaggle_full_training.ipynb`).
- `tests/`: Kiểm thử tự động (`unit/`, `integration/`, `e2e/` — **36/36 PASS**).
- `data/`: Dữ liệu raw (`data/raw/paysim.csv`) và processed.
- `artifacts/`: Model artifacts đã huấn luyện (`ml/`, `dl/`, `risk_config.json`).
- `docs/` & `reports/`: Tài liệu thiết kế, kiểm toán leakage (`reports/leakage_audit.md`), báo cáo đánh giá (`reports/model_evaluation.md`), phân tích lỗi (`reports/error_analysis.md`) và 4 biểu đồ (`reports/figures/`).

## 3. Kết quả Benchmark Chính Thức trên PaySim Full (`6,362,620` giao dịch)

Tất cả 4 bộ phát hiện được đánh giá trên **cùng tập Holdout Test theo thời gian** (`918,617` giao dịch, `step 379–743`, `4,006` ca fraud thật), với ngưỡng và trọng số Risk Fusion (`w_fraud=0.70, w_anomaly=0.20, w_rules=0.10`) chọn hoàn toàn trên tập Validation (`step 324–378`):

| Detector | Threshold | Precision | Recall | F1-score | PR-AUC | ROC-AUC | TP | FP | FN | Alert Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `xgboost_only` | 0.9974 | 99.97% | 99.30% | 0.9964 | 0.9998 | 1.0000 | 3,978 | 1 | 28 | 0.43% |
| `gru_autoencoder_only` *(unsupervised)* | 0.5000 | 54.25% | 97.15% | 0.6962 | 0.3982 | 0.9972 | 3,892 | 3,282 | 114 | 0.78% |
| `rules_only` | 0.5500 | 99.68% | 45.98% | 0.6293 | 0.8094 | 0.9813 | 1,842 | 6 | 2,164 | 0.20% |
| **`hybrid_risk_engine`** | **0.7907** | **99.93%** | **99.78%** | **0.9985** | **0.9996** | **1.0000** | **3,997** | **3** | **9** | **0.44%** |

- **Điểm nổi bật:** `hybrid_risk_engine` đạt `F1 = 0.9985` và `Recall = 99.78%` (vượt tất cả mô hình đơn lẻ, giảm số ca bỏ sót `FN` từ `28` xuống `9` trong khi chỉ báo nhầm `3` ca trên `914,611` giao dịch bình thường). `GRU Autoencoder` huấn luyện hoàn toàn không dùng nhãn fraud vẫn đạt `Recall = 97.15%` (`ROC-AUC = 0.9972`).
- **Báo cáo chi tiết:** Xem [reports/model_evaluation.md](reports/model_evaluation.md), [reports/error_analysis.md](reports/error_analysis.md) và thư mục [reports/figures/](reports/figures/).
- **Ghi chú trung thực:** Các đặc trưng số dư trước giao dịch (`old_balance_org`, `is_emptying_account`) và hành vi quá khứ phía người nhận (`RecipientRollingState`) đều hợp lệ trước giao dịch (chặn cứng `newbalanceOrig`, `newbalanceDest`, `oldbalanceDest`, `isFraud`). Tuy nhiên trong bộ giả lập PaySim, kịch bản gian lận có xu hướng rút cạn số dư nên chỉ số benchmark cao; gian lận ngân hàng thực tế đa dạng và phức tạp hơn.

## 4. Cài đặt & Khởi chạy nhanh

### A. Chạy trọn bộ bằng 1 lệnh Docker Compose (Khuyến nghị)

```powershell
# Lần đầu (hoặc sau khi cập nhật code)
docker compose up --build

# Những lần sau
docker compose up
```

- **Giao diện Analyst Workbench (Docker):** http://localhost:3000
- **API Swagger Docs:** http://localhost:8000/docs

### B. Chạy phát triển local (Windows PowerShell)

```powershell
# Terminal 1 — FastAPI Backend (http://localhost:8000/docs)
.\.venv\Scripts\uvicorn.exe api.main:app --app-dir backend --reload

# Terminal 2 — Frontend Analyst Workbench (http://localhost:5173)
cd frontend
npm run dev
```

### C. Huấn luyện mô hình & Nạp dữ liệu mẫu

```powershell
# Huấn luyện trên PaySim thật (hoặc synthetic smoke CSV)
.\.venv\Scripts\python.exe scripts/train_baseline.py --input data/raw/paysim.csv --dataset-label paysim_full_v2

# Nạp tài khoản khách hàng mẫu vào DB (bao gồm old_balance_org)
.\.venv\Scripts\python.exe scripts/seed_demo_db.py --csv data/raw/paysim.csv --max-accounts 25
```

## 5. Kiểm thử tự động

```powershell
# Backend (36 unit + integration + E2E tests)
.\.venv\Scripts\pytest.exe -q

# Frontend TypeScript & Vite production build
npm --prefix frontend run build
```

## 6. REST API Endpoints

| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/health` | Kiểm tra trạng thái DB và model artifacts (`loaded`/`not_loaded`) |
| `POST` | `/api/v1/auth/register` | Tạo tài khoản chuyên viên/trưởng nhóm nội bộ (`users`) |
| `POST` | `/api/v1/auth/login` | Đăng nhập nội bộ (mật khẩu hoặc 1 chạm `demo_role`: `analyst`/`admin`) |
| `GET` | `/api/v1/auth/me` | Xác thực Bearer token hiện tại |
| `GET` | `/api/v1/auth/demo-accounts` | Danh sách tài khoản khách hàng mẫu phục vụ kiểm thử |
| `POST` | `/api/v1/transactions/evaluate` | Chấm điểm 1 giao dịch (idempotent), trả TreeSHAP & tự tạo Alert nếu có rủi ro |
| `GET` | `/api/v1/alerts` | Hàng đợi cảnh báo kèm bộ đếm KPI, lọc `status`/`risk_level` và sắp xếp |
| `GET` | `/api/v1/alerts/{alert_id}` | Hồ sơ chi tiết cảnh báo: 3 điểm, TreeSHAP, lịch sử 2 phía & nhật ký duyệt |
| `POST` | `/api/v1/alerts/{alert_id}/decisions` | Ghi nhận quyết định append-only (`SUSPICIOUS`/`FALSE_ALARM`/`NEEDS_REVIEW`) + lock `version` |
| `GET` | `/api/v1/accounts` | Danh sách tài khoản khách hàng hiện có |
| `GET` | `/api/v1/accounts/{account_id}/profile` | Hồ sơ hành vi tổng hợp của khách hàng |
| `GET` | `/api/v1/accounts/{account_id}/assessments` | Lịch sử các lần chấm điểm rủi ro của khách hàng |
| `GET` | `/api/v1/accounts/{account_id}/transactions` | Lịch sử giao dịch của khách hàng (kèm `old_balance_org`) |

## 7. Giới hạn đã ghi nhận

- Dữ liệu PaySim mang tính mô phỏng nên không phản ánh đầy đủ mọi kịch bản lừa đảo ngoài thực tế (social engineering, thiết bị, IP, vị trí địa lý).
- `fraud_score` chưa qua post-hoc probability calibration (Platt/Isotonic).
- Quyết định của chuyên viên trong `alert_decisions` mang tính hỗ trợ vận hành; nếu dùng lại để huấn luyện lại mô hình cần xử lý selection bias vì chỉ các ca bị cảnh báo mới được duyệt.
- Chưa tích hợp streaming thời gian thực (Kafka) hay giám sát concept drift tự động trong phạm vi bản hiện tại.
