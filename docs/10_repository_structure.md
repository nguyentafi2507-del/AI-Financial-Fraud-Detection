# 10 — Repository Structure (Updated: Backend / Frontend Split)

Cấu trúc thư mục thực tế của project (tách rõ `backend/` và `frontend/` ở thư mục gốc):

```text
AI-Powered Fraud Detection System/
│
├── backend/                     # Toàn bộ Backend & lõi AI/ML (Python)
│   ├── api/                     # FastAPI HTTP interface
│   │   ├── main.py
│   │   ├── dependencies.py
│   │   ├── routes/
│   │   ├── schemas/
│   │   └── services/
│   ├── database/                # SQLAlchemy ORM, connection & repositories
│   │   ├── models.py
│   │   ├── connection.py
│   │   └── repositories/
│   ├── src/                     # Lõi AI/ML & nghiệp vụ (không phụ thuộc notebook)
│   │   ├── common/              # config.py, logging_config.py
│   │   ├── data/                # loader.py, preprocessing.py
│   │   ├── behavioral/          # schema.py, profiler.py, feature_extractor.py
│   │   ├── models/              # xgboost_model.py, gru_autoencoder.py, evaluation.py, inference.py
│   │   ├── detection/           # rule_engine.py, risk_engine.py
│   │   └── recommendations/     # recommendation_engine.py
│   ├── alembic/                 # Database migrations
│   ├── alembic.ini
│   ├── Dockerfile
│   ├── requirements.txt
│   └── requirements-docker.txt
│
├── frontend/                    # Toàn bộ giao diện Mobile-First Web App (React + TS + Vite)
│   ├── src/
│   │   ├── components/          # 4 màn hình Mobile App, BottomSheet, RiskGauge & 6 đồ thị Recharts
│   │   ├── lib/                 # API client & bộ dịch tiếng Việt
│   │   └── types/               # TypeScript API types
│   ├── public/                  # PWA manifest.json
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── vite.config.ts
│
├── scripts/                     # CLI vận hành (smoke generator, train_baseline, seed_demo_db, docker_entrypoint)
├── notebooks/                   # Nghiên cứu, EDA và thử nghiệm training
├── tests/                       # Kiểm thử tự động (unit/, integration/, e2e/)
├── data/                        # Dữ liệu raw/processed (không commit CSV lớn)
├── artifacts/                   # Model/preprocessor/schema đã train (ml/, dl/)
├── docs/                        # Tài liệu thiết kế, kế hoạch và decision log
├── reports/                     # Báo cáo đánh giá, kiểm toán leakage và hình ảnh
│
├── docker-compose.yml           # Chạy trọn bộ db + api + frontend bằng 1 lệnh
├── pyproject.toml               # Cấu hình pytest (pythonpath = ["backend", "."]) & ruff
├── .env.example
├── .gitignore
├── .dockerignore
└── README.md
```

## Trách nhiệm từng thư mục

- `backend/`: toàn bộ mã nguồn Python phía máy chủ (`api/`, `database/`, `src/`, `alembic/`, `Dockerfile`, `requirements*.txt`).
- `frontend/`: giao diện Mobile-First Web App (React + Vite + Tailwind CSS + Recharts), giao tiếp với `backend/api` hoàn toàn qua HTTP JSON.
- `scripts/`: các lệnh CLI độc lập cho training, seeding và khởi động container.
- `notebooks/`: nghiên cứu, EDA; khi logic ổn định sẽ chuyển vào `backend/src/`.
- `tests/`: unit, integration và end-to-end tests chạy trực tiếp bằng `pytest` từ thư mục gốc.
- `data/`, `artifacts/`, `docs/`, `reports/`: dữ liệu, model artifacts, tài liệu thiết kế và báo cáo.
