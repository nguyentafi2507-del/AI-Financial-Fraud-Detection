# AI-Powered Financial Fraud Detection & Behavioral Anomaly Analysis

Hệ thống hỗ trợ đánh giá rủi ro giao dịch tài chính kết hợp phân tích hành vi theo từng tài khoản, mô hình học có giám sát (XGBoost), mô hình phát hiện bất thường theo chuỗi (GRU Autoencoder) và bộ luật nghiệp vụ có thể giải thích.

> **Trạng thái hiện tại:** **IMPLEMENTED & SMOKE-VERIFIED (Baseline v0.1)** — Toàn bộ khung sườn modular monolith, pipeline không data leakage, baseline models, FastAPI, SQLAlchemy/PostgreSQL, Streamlit dashboard, Docker Compose và bộ kiểm thử đã được triển khai và kiểm chứng trên dữ liệu synthetic chuẩn schema PaySim. Chưa chạy huấn luyện/đánh giá trên file `data/raw/paysim.csv` gốc từ Kaggle.

> **Nguyên tắc sử dụng có trách nhiệm:** Hệ thống chỉ đóng vai trò **công cụ hỗ trợ ra quyết định (decision support)**. Điểm rủi ro không phải kết luận pháp lý xác nhận gian lận; hệ thống không tự động khóa tài khoản, hủy giao dịch hoặc hoàn tiền.

---

## 1. Kiến trúc hệ thống (Modular Monolith)

```mermaid
flowchart TD
    U[Demo Operator / Analyst] --> UI[Streamlit Dashboard]
    UI -->|HTTP JSON| API[FastAPI Backend]
    API --> VALID[Pydantic Validation]
    VALID --> FE[Past-Only Behavioral Feature Extractor]
    FE --> XGB[XGBoost Fraud Classifier]
    FE --> GRU[GRU Sequence Autoencoder]
    FE --> RULE[Interpretable Rule Engine]
    XGB --> RISK[Risk Assessment Engine]
    GRU --> RISK
    RULE --> RISK
    RISK --> REC[Template Recommendation Engine]
    REC --> DB[(PostgreSQL / SQLite)]
    RISK --> API
    API --> UI
```

## 2. Cấu trúc thư mục

- `src/common/`: cấu hình môi trường (`config.py`) và structured JSON logging (`logging_config.py`).
- `src/data/`: nạp PaySim, kiểm tra schema (`loader.py`), làm sạch, loại cột leakage và chia temporal split (`preprocessing.py`).
- `src/behavioral/`: schema đặc trưng có version (`schema.py`), hồ sơ hành vi tài khoản (`profiler.py`) và bộ trích xuất đặc trưng past-only đồng nhất batch/online (`feature_extractor.py`).
- `src/models/`: `XGBoostFraudPredictor`, `GRUAnomalyPredictor`, bộ chỉ số đánh giá imbalanced (`evaluation.py`) và `HybridModelService` (`inference.py`).
- `src/detection/`: `RuleEngine` (`rule_engine.py`) và `RiskAssessmentEngine` (`risk_engine.py`).
- `src/recommendations/`: `RecommendationEngine` dạng template (`recommendation_engine.py`).
- `database/`: ORM models SQLAlchemy 2.0 (`models.py`), quản lý kết nối (`connection.py`), repositories (`repositories/`) và cấu hình `alembic/`.
- `api/`: FastAPI app (`main.py`), schemas (`schemas/`), routes (`routes/`) và `TransactionEvaluationService` (`services/`).
- `dashboard/`: Streamlit UI (`app.py`) tách biệt hoàn toàn khỏi logic mô hình.
- `scripts/`: `generate_synthetic_paysim.py`, `train_baseline.py`, `seed_demo_db.py`.
- `notebooks/`: `01_eda.ipynb` → `04_gru_autoencoder.ipynb`.
- `tests/`: unit tests (data, features/anti-leakage, rules/risk, models), integration tests (API) và end-to-end tests.
- `reports/`: báo cáo kiểm toán leakage (`leakage_audit.md`), đánh giá baseline (`model_evaluation.md`) và báo cáo chi tiết triển khai (`baseline_implementation_report.md`).

## 3. Cài đặt nhanh (Windows PowerShell)

```powershell
# 1. Kích hoạt virtual environment Python 3.11
.\.venv\Scripts\Activate.ps1

# 2. (Nếu tạo mới) cài thư viện
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu

# 3. Tạo file biến môi trường local
Copy-Item .env.example .env
```

## 4. Chạy Baseline Pipeline & Demo

### A. Chế độ Smoke Baseline (khi chưa tải `data/raw/paysim.csv`)

```powershell
# Tạo dữ liệu synthetic chuẩn schema PaySim
python scripts/generate_synthetic_paysim.py

# Huấn luyện XGBoost + GRU + Risk Fusion & xuất artifacts + báo cáo đánh giá
python scripts/train_baseline.py --input data/processed/synthetic_paysim_smoke.csv --dataset-label synthetic_smoke_paysim_schema

# Nạp tài khoản mẫu vào DB
python scripts/seed_demo_db.py --csv data/processed/synthetic_paysim_smoke.csv
```

### B. Chế độ dữ liệu PaySim thật (sau khi tải từ Kaggle)

Đặt file CSV vào `data/raw/paysim.csv` theo hướng dẫn ở `data/README.md`, sau đó chạy:

```powershell
python scripts/train_baseline.py --input data/raw/paysim.csv --dataset-label paysim_v1
python scripts/seed_demo_db.py --csv data/raw/paysim.csv --max-accounts 25
```

### C. Khởi chạy API & Dashboard

```powershell
# Terminal 1 — FastAPI Backend (http://localhost:8000/docs)
uvicorn api.main:app --reload

# Terminal 2 — Streamlit Dashboard (http://localhost:8501)
streamlit run dashboard/app.py
```

### D. Khởi chạy bằng Docker Compose (PostgreSQL + API + Dashboard)

```powershell
docker compose up --build
```

## 5. Kiểm thử

```powershell
pytest
```

## 6. REST API Endpoints

| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/health` | Kiểm tra trạng thái DB và model artifacts (`loaded`/`not_loaded`) |
| `POST` | `/api/v1/transactions/evaluate` | Đánh giá 1 giao dịch mới và lưu assessment |
| `GET` | `/api/v1/accounts` | Danh sách synthetic accounts hiện có |
| `GET` | `/api/v1/accounts/{account_id}/profile` | Hồ sơ hành vi của tài khoản |
| `GET` | `/api/v1/accounts/{account_id}/assessments` | Lịch sử các lần đánh giá rủi ro |
| `GET` | `/api/v1/accounts/{account_id}/transactions` | Lịch sử giao dịch của tài khoản |

## 7. Giới hạn đã ghi nhận

- Dữ liệu synthetic không phản ánh toàn bộ bối cảnh ngân hàng thực tế hoặc phishing/social engineering.
- `fraud_score` chưa qua post-hoc probability calibration.
- `anomaly_score` phản ánh mức sai lệch chuỗi hành vi, không đồng nghĩa giao dịch là gian lận.
- Chưa bao gồm streaming (Kafka), online concept-drift monitoring, LLM explanation hoặc multi-tenant auth trong phạm vi MVP.
