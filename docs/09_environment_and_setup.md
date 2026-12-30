# 09 — Environment & Setup Guide

## 1. Công cụ cần chuẩn bị

- Python 3.11 (đang dùng `Python 3.11.9` trong `.venv`).
- Node.js 22+ & npm (cho `frontend/` React + Vite + Tailwind CSS + Recharts).
- Git & GitHub.
- VS Code hoặc IDE tương đương.
- JupyterLab / Notebook (nằm trong `backend/requirements.txt`).
- Docker Desktop (khuyến nghị để chạy trọn bộ PostgreSQL + API + Frontend chỉ bằng 1 lệnh).
- Kaggle account để tải PaySim vào `data/raw/paysim.csv`.

## 2. Tạo môi trường Python Backend

Windows PowerShell (tại thư mục gốc dự án):

```powershell
# Tạo virtual environment
py -3.11 -m venv .venv

# Kích hoạt (nếu muốn dùng trực tiếp; hoặc gọi thẳng .\.venv\Scripts\python.exe)
.\.venv\Scripts\Activate.ps1

# Nâng cấp pip
python -m pip install --upgrade pip

# Cài dependencies backend (PyTorch CPU)
pip install -r backend/requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
```

Nếu PowerShell chặn activation:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Kiểm tra nhanh:
```powershell
.\.venv\Scripts\python.exe -c "import numpy, pandas, sklearn, xgboost, torch, fastapi, sqlalchemy, pytest; print('Backend Environment OK')"
```

## 3. Cài đặt Frontend (Mobile-First Web App)

```powershell
cd frontend
npm install
```

Kiểm tra build:
```powershell
npm run build
```

## 4. Dataset & Environment variables

1. Đặt file PaySim CSV vào `data/raw/paysim.csv` (xem `data/README.md`; không commit file CSV lớn lên Git).
2. Copy `.env.example` thành `.env` nếu muốn tùy biến local (`DATABASE_URL`, `LOG_LEVEL`, `POSTGRES_*`, `FRONTEND_PORT`). Không commit `.env`.

## 5. Cách 1 — Chạy trọn bộ bằng Docker Compose (Khuyến nghị)

```powershell
docker compose up --build -d
```

- **Mobile App (React + Recharts):** `http://localhost:3000`
- **FastAPI Swagger Docs:** `http://localhost:8000/docs`
- **PostgreSQL 16:** `localhost:5432`
- Container `api` tự động kiểm tra artifact & seed 16 tài khoản mẫu nếu DB trống (`scripts/docker_entrypoint.py`).
- Dừng stack: `docker compose down`.

## 6. Cách 2 — Chạy chế độ phát triển Local (không cần Docker)

Terminal 1 — Backend API:
```powershell
.\.venv\Scripts\uvicorn.exe api.main:app --app-dir backend --reload
```

Terminal 2 — Mobile Frontend:
```powershell
cd frontend
npm run dev
# Truy cập http://localhost:5173
```

## 7. Chạy kiểm thử & Huấn luyện Baseline

```powershell
# Chạy toàn bộ 25 tests (pytest tự đọc pythonpath = ["backend", "."] từ pyproject.toml)
.\.venv\Scripts\pytest.exe

# Chạy huấn luyện trên tập PaySim thật
.\.venv\Scripts\python.exe scripts/train_baseline.py --input data/raw/paysim.csv --dataset-label paysim_v1 --nrows 500000
```

## 8. Quy tắc môi trường

- Dùng `.venv` riêng cho backend Python và `frontend/node_modules/` riêng cho frontend.
- Không commit `.venv/`, `frontend/node_modules/`, `frontend/dist/`, `.env`, `data/raw/*`, `Paper/`, `Dataset/`.
- Không chia sẻ API keys, database passwords hoặc token trên GitHub.
