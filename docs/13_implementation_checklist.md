# 13 — Implementation Checklist (Current Status v0.3)

## Phase 0 — Project setup

- [x] Tạo GitHub repository (`origin` đã liên kết).
- [x] Tổ chức cấu trúc `backend/` + `frontend/` tại thư mục gốc.
- [x] Tạo `.venv` (Python 3.11.9) và cài `backend/requirements.txt` + `frontend/package.json`.
- [x] Tạo `.gitignore`, `.dockerignore`, `.env.example`, `pyproject.toml`.
- [x] Tạo `README.md` và `data/README.md`.
- [x] Commit và push bộ khung nền ban đầu.

## Phase 1 — Data foundation

- [x] Tải PaySim vào `data/raw/paysim.csv` (~493 MB).
- [x] Viết data loader & schema validation (`backend/src/data/loader.py`).
- [x] Tạo temporal split (`backend/src/data/preprocessing.py`).
- [x] Viết leakage audit report (`reports/leakage_audit.md`).
- [x] Viết tests cho preprocessing (`tests/unit/test_data_pipeline.py`).
- [ ] Chạy EDA notebook (`notebooks/01_eda.ipynb`) trên toàn bộ `data/raw/paysim.csv` và lưu biểu đồ vào `reports/figures/`.

## Phase 2 — Behavioral features

- [x] Chốt feature schema `v1.0.0` (`backend/src/behavioral/schema.py`).
- [x] Viết account profiler (`backend/src/behavioral/profiler.py`).
- [x] Viết rolling feature extractor & sequence builder (`backend/src/behavioral/feature_extractor.py`).
- [x] Viết cold-start behavior.
- [x] Viết 8 feature tests & kiểm chứng training/inference parity (`tests/unit/test_behavioral_features.py`).

## Phase 3 — Models

- [x] Xây dựng pipeline XGBoost & GRU Autoencoder (`backend/src/models/`, `scripts/train_baseline.py`).
- [x] Smoke-train, so sánh 4 detector & xuất artifacts trên dữ liệu synthetic chuẩn PaySim.
- [x] Viết inference wrappers (`HybridModelService`) & test artifact loading (`tests/unit/test_models.py`).
- [ ] Chạy huấn luyện & so sánh 4 mô hình chính thức trên `data/raw/paysim.csv` gốc.
- [ ] Viết error analysis (FP/FN) và cân nhắc SHAP + Probability Calibration.

## Phase 4 — Risk engine

- [x] Implement 7 rules (`backend/src/detection/rule_engine.py`).
- [x] Chuẩn hóa model outputs & validation grid search fusion weights (`backend/src/detection/risk_engine.py`).
- [x] Implement 3 risk levels (`NORMAL`, `UNUSUAL`, `HIGH_RISK`).
- [x] Implement reason mapping & recommendation templates (`backend/src/recommendations/recommendation_engine.py`).
- [x] Test edge cases (`tests/unit/test_rules_and_risk.py`).

## Phase 5 — API & database

- [x] Tạo database connection, 5 ORM models, Alembic config & repositories (`backend/database/`, `backend/alembic/`).
- [x] Tạo Pydantic schemas (`extra="forbid"`), model service & evaluation service (`backend/api/`).
- [x] Tạo đầy đủ 6 endpoints (`/health`, `/evaluate`, `/accounts`, `/profile`, `/assessments`, `/transactions`).
- [x] Bật `CORSMiddleware` và chạy 5 API integration tests (`tests/integration/test_api.py`).

## Phase 6 — Mobile-First Frontend (`frontend/`)

- [x] Tạo Mobile-First Web App / PWA (React + TypeScript + Vite + Tailwind CSS + Recharts, 100% tiếng Việt).
- [x] Kết nối API qua HTTP JSON (Vite proxy dev + Nginx reverse proxy production).
- [x] Tạo 4 màn hình (`Tổng quan`, `Kiểm tra`, `Đồ thị`, `Cảnh báo`) + Bottom Sheets.
- [x] Tích hợp 6 đồ thị mô tả tương tác + SVG Risk Gauge + Radar 5 trục.
- [x] Xử lý lỗi API/mất kết nối và trạng thái Cold-start.

## Phase 7 — Release

- [x] Chạy test suite (`25/25 PASSED`) và end-to-end smoke scenario.
- [x] Đo latency API (`median = 18.73 ms`, `p95 = 20.31 ms`).
- [x] Viết `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml` và `scripts/docker_entrypoint.py`.
- [x] Cập nhật đồng bộ toàn bộ `README.md`, `docs/` và `reports/`.
- [ ] Commit & push bản nâng cấp `v0.3` (`backend/` + `frontend/` Mobile Charts + Docker 1-lệnh).
- [ ] Hoàn thiện kết quả PaySim thật, chụp screenshots/demo và tag release `v1.0.0`.
