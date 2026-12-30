# AI-Powered Financial Fraud Detection & Behavioral Anomaly Analysis

Hệ thống hỗ trợ đánh giá rủi ro giao dịch tài chính kết hợp phân tích hành vi theo từng tài khoản, mô hình học có giám sát (XGBoost), mô hình phát hiện bất thường theo chuỗi (GRU Autoencoder) và bộ luật nghiệp vụ có thể giải thích.

> **Trạng thái hiện tại:** **IMPLEMENTED & SMOKE-VERIFIED (Baseline v0.3 — `backend/` + `frontend/` Mobile-First Analytics)** — Toàn bộ khung sườn modular monolith tách biệt `backend/` và `frontend/`, pipeline không data leakage, baseline models (XGBoost + GRU Autoencoder), FastAPI, PostgreSQL/SQLAlchemy, giao diện Mobile-First Web App 100% tiếng Việt ưu tiên 6 đồ thị mô tả (React + Vite + Tailwind CSS + Recharts), Docker Compose 1-lệnh và bộ kiểm thử 25/25 `pytest` đã được kiểm chứng trên dữ liệu synthetic chuẩn schema PaySim. Chưa chạy huấn luyện/đánh giá đầy đủ trên file `data/raw/paysim.csv` gốc từ Kaggle.

> **Nguyên tắc sử dụng có trách nhiệm:** Hệ thống chỉ đóng vai trò **công cụ hỗ trợ ra quyết định (decision support)**. Điểm rủi ro không phải kết luận pháp lý xác nhận gian lận; hệ thống không tự động khóa tài khoản, hủy giao dịch hoặc hoàn tiền.

---

## 1. Kiến trúc hệ thống (Modular Monolith)

```mermaid
flowchart TD
    U[Demo Operator / Analyst] --> UI[Mobile-First Web App (React + Vite)]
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

## 2. Cấu trúc thư mục (Backend / Frontend tách biệt)

- `backend/`: Toàn bộ Backend & lõi AI/ML viết bằng Python:
  - `backend/api/`: FastAPI (`main.py`, `routes/`, `schemas/`, `services/`).
  - `backend/database/`: SQLAlchemy 2.0 ORM (`models.py`), `connection.py`, `repositories/`.
  - `backend/src/`: Lõi AI & nghiệp vụ (`common/`, `data/`, `behavioral/`, `models/`, `detection/`, `recommendations/`).
  - `backend/alembic/` & `backend/alembic.ini`: Database migrations.
  - `backend/Dockerfile`, `backend/requirements.txt`, `backend/requirements-docker.txt`.
- `frontend/`: Toàn bộ giao diện Mobile-First Web App (React + TypeScript + Vite + Tailwind CSS + Recharts, 100% tiếng Việt, có `frontend/Dockerfile` + `nginx.conf`).
- `scripts/`: CLI vận hành (`generate_synthetic_paysim.py`, `train_baseline.py`, `seed_demo_db.py`, `docker_entrypoint.py`).
- `notebooks/`: Nghiên cứu & EDA (`01_eda.ipynb` → `04_gru_autoencoder.ipynb`).
- `tests/`: Kiểm thử tự động (`unit/`, `integration/`, `e2e/`).
- `data/`: Dữ liệu raw (`data/raw/paysim.csv`) và processed.
- `artifacts/`: Model artifacts đã huấn luyện (`ml/`, `dl/`, `risk_config.json`).
- `docs/` & `reports/`: Tài liệu thiết kế, decision log và báo cáo đánh giá/kiểm toán leakage.

## 3. Cài đặt nhanh (Windows PowerShell)

```powershell
# 1. Kích hoạt virtual environment Python 3.11
.\.venv\Scripts\Activate.ps1

# 2. (Nếu tạo mới) cài thư viện Python backend
pip install -r backend/requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu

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

### C. Khởi chạy trọn bộ chỉ bằng 1 lệnh Docker Compose (Khuyến nghị)

Toàn bộ **PostgreSQL + FastAPI + Mobile-First Frontend** được đóng gói sẵn trong Docker Compose. Khi chạy lần đầu, container `api` sẽ tự kiểm tra artifact & tự động seed tài khoản demo nếu DB còn trống (`AUTO_BOOTSTRAP_DEMO=true`):

```powershell
# Lần đầu (hoặc sau khi sửa code)
docker compose up --build

# Những lần sau
docker compose up

# Chạy nền (không chiếm terminal) và dừng lại khi xong
docker compose up -d
docker compose down
```

- **Giao diện Mobile App (Docker):** http://localhost:3000
- **API Swagger Docs:** http://localhost:8000/docs

### D. Khởi chạy chế độ phát triển local (không dùng Docker)

```powershell
# Terminal 1 — FastAPI Backend (http://localhost:8000/docs)
.\.venv\Scripts\uvicorn.exe api.main:app --app-dir backend --reload

# Terminal 2 — Mobile-First Frontend (http://localhost:5173)
cd frontend
npm run dev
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
