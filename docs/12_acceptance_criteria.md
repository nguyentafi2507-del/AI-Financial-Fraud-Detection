# 12 — Acceptance Criteria

Dự án chỉ được xem là hoàn thành MVP `v1.0.0` khi đáp ứng đầy đủ các tiêu chí dưới đây (đã đánh dấu đúng trạng thái hiện tại `v2.0.0-enhanced` — Full PaySim 6.36M Benchmarked).

## A. Data pipeline

- [x] Có hướng dẫn tải và đặt dataset (`data/README.md`, đã có `data/raw/paysim.csv`).
- [x] Có EDA notebook (`notebooks/01_eda.ipynb`, `02_behavioral_analysis.ipynb` — cần chạy lại trên PaySim thật để chốt số liệu).
- [x] Có preprocessing pipeline tái sử dụng (`backend/src/data/`).
- [x] Có temporal split không chồng lấn `step`.
- [x] Có leakage audit (`reports/leakage_audit.md` v2.0 + test tự động).
- [x] Có feature schema version (`v2.0.0` tại `backend/src/behavioral/schema.py` — 37 tabular + 8×13 sequence).

## B. Behavioral analysis

- [x] Có account profile (`backend/src/behavioral/profiler.py`).
- [x] Có rolling transaction count (`1h`, `24h`, `7d`).
- [x] Có amount statistics (median, p90, max, mean, std, log-IQR).
- [x] Có recipient novelty/history feature (`is_new_recipient`, `recipient_txn_count`, `unique_recipients_24h`).
- [x] Có time gap feature (`time_since_last_txn`).
- [x] Có cold-start handling (`insufficient_history` + cảnh báo minh bạch).
- [x] Có test đảm bảo không dùng dữ liệu tương lai & khớp tuyệt đối batch vs online.

## C. AI models

- [x] XGBoost được train và lưu artifact (đã train & verify trên PaySim full 6.36M `paysim_full_v2`).
- [x] GRU Autoencoder được train và lưu artifact (đã train & verify trên PaySim full 6.36M `paysim_full_v2`, chuẩn hóa `log10_sigmoid`).
- [x] Inference chạy độc lập notebook (`backend/src/models/inference.py`).
- [x] Có preprocessing artifacts (`sequence_scaler.joblib`, `feature_schema.json`).
- [x] Có threshold configuration (`metadata.json`, `artifacts/risk_config.json`).
- [x] Có Precision, Recall, F1, PR-AUC (pipeline tính tự động trong `scripts/train_baseline.py`).
- [x] Có model comparison chính thức trên **PaySim gốc** (`data/raw/paysim.csv` 6.36M dòng — `reports/model_evaluation.md` & `README.md`).
- [x] Có error analysis (FP/FN, cold-start, amount cực trị) + 4 biểu đồ PNG trên **PaySim gốc** (`reports/error_analysis.md`, `reports/figures/`).

## D. Risk & recommendation

- [x] Fraud score, anomaly score và rule signals được tạo.
- [x] Risk score có công thức/weights được ghi lại (`artifacts/risk_config.json`).
- [x] Risk thresholds được chọn từ validation (`tune_on_validation`).
- [x] Risk levels có định nghĩa (`NORMAL`, `UNUSUAL`, `HIGH_RISK`).
- [x] Reasons gắn với signals thực tế.
- [x] Recommendations không tự khẳng định fraud.
- [x] Không có hành động tài chính tự động.

## E. Backend & database

- [x] FastAPI chạy được (`backend/api/main.py`, có `CORSMiddleware`).
- [x] Có health endpoint (`GET /health`).
- [x] Có evaluate endpoint (`POST /api/v1/transactions/evaluate`).
- [x] Có account profile & accounts endpoints (`GET /api/v1/accounts`, `.../profile`, `.../transactions`).
- [x] Có assessment history endpoint (`GET /api/v1/accounts/{account_id}/assessments`).
- [x] Validation (`extra="forbid"`) và error handling có cấu trúc (`404`, `422`, `503`, `500`).
- [x] Assessment được lưu vào PostgreSQL / SQLite (`backend/database/`).
- [x] Model load một lần theo vòng đời ứng dụng (FastAPI lifespan).

## F. Mobile-First Frontend (`frontend/` — React + TypeScript + Vite + Recharts)

- [x] Có giao diện hồ sơ hành vi tài khoản ưu tiên 6 đồ thị mô tả tương tác.
- [x] Có form đánh giá transaction (kèm kịch bản điền nhanh).
- [x] Hiển thị scores, SVG Risk Gauge, Radar 5 trục và risk level.
- [x] Hiển thị tín hiệu luật và lý do tiếng Việt.
- [x] Hiển thị khuyến nghị Human-in-the-Loop và giới hạn sử dụng.
- [x] Hiển thị lịch sử đánh giá & biểu đồ xu hướng điểm rủi ro.

## G. Quality & delivery

- [x] Unit tests (`22` tests).
- [x] API integration tests (`5` tests).
- [x] End-to-end smoke test (`1` test — tổng `28/28 PASSED`).
- [x] Docker Compose 1-lệnh (`db` + `api` + `frontend` trên port `3000`).
- [x] README setup/run, architecture diagram và bảng benchmark PaySim gốc 6.36M.
- [x] GitHub không chứa secrets/dataset bị hạn chế (`.gitignore` chặn `.env`, `.venv`, `data/raw/*`, `Paper/`, `Dataset/`).
- [x] Limitations được công bố rõ.
- [ ] Demo screenshots/GIF giao diện app trong README (tùy chọn hoàn thiện thêm).

## Điều kiện không được bỏ qua

Một giao diện đẹp không bù được:
- data leakage.
- đánh giá sai do random split không phù hợp.
- model không load được ngoài notebook.
- metric không được báo cáo.
- kết quả demo hard-code nhưng mô tả là model inference thật.
