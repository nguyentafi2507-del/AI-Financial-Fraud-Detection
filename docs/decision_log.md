# Decision Log

Ghi lại các quyết định ảnh hưởng đến kiến trúc và phạm vi. Mỗi thay đổi cần nêu lý do và tác động.

| ID | Decision | Current choice | Status |
|---|---|---|---|
| D-001 | Dataset | PaySim (`data/raw/paysim.csv`, kèm synthetic smoke để kiểm thử) | Accepted |
| D-002 | System mode | Historical + New Transaction | Accepted |
| D-003 | Supervised model | XGBoost (`backend/src/models/xgboost_model.py`) | Accepted |
| D-004 | Deep Learning model | GRU Autoencoder (`backend/src/models/gru_autoencoder.py`) | Accepted |
| D-005 | Explanation | Template-based Human-in-the-Loop (`backend/src/recommendations/`) | Accepted |
| D-006 | Backend | FastAPI + SQLAlchemy 2.0 (`backend/`) | Accepted |
| D-007 | Frontend | React 19 + Vite + TypeScript + Tailwind CSS + Recharts (Mobile-First Web App / PWA tại `frontend/`) | Accepted |
| D-008 | Database | PostgreSQL 16 (Docker) + SQLite fallback cho test/local | Accepted |
| D-009 | Deployment | Docker Compose 1-lệnh (`db` + `api` + `frontend` port `3000`) | Accepted |
| D-010 | LLM | Excluded from MVP | Accepted |
| D-011 | Streaming | Excluded from MVP | Accepted |

## Quy tắc thay đổi

Khi thay đổi một quyết định:
1. Ghi ngày thay đổi.
2. Nêu quyết định cũ và mới.
3. Giải thích lý do.
4. Liệt kê tài liệu/code bị ảnh hưởng.
5. Chạy lại các tests liên quan.

## Change log

- **2026-12-27 — D-007 (Frontend):** Đổi từ `Streamlit` sang **React + Vite + TypeScript + Tailwind CSS** thiết kế theo phong cách ứng dụng di động (**Mobile-First Web App / PWA**, 100% tiếng Việt) tại `frontend/`.
  - **Lý do:** Đáp ứng trải nghiệm trực quan, dễ thao tác kiểu ứng dụng ngân hàng di động (bottom tab bar, bottom sheets, SVG risk gauge, preset 1 chạm) đồng thời vẫn giữ nguyên ranh giới kiến trúc chỉ giao tiếp với FastAPI qua HTTP JSON.
  - **Ảnh hưởng:** Xóa thư mục `dashboard/`, thêm `frontend/`, bật `CORSMiddleware` tại `api/main.py`, cập nhật `docker-compose.yml`, `Dockerfile`, `.gitignore` và `README.md`.
- **2026-12-30 — Reorganize Repository Structure (`backend/` + `frontend/`):** Gom toàn bộ mã nguồn Python backend (`api/`, `database/`, `src/`, `alembic/`, `Dockerfile`, `requirements*.txt`) vào thư mục `backend/` song song với `frontend/` để phân tách rõ tầng Backend/AI và Frontend ở gốc repository. Cập nhật `PROJECT_ROOT` (`parents[3]`), `pyproject.toml`, `backend/Dockerfile`, `docker-compose.yml`, `scripts/`, `notebooks/` và `README.md`.
