# 12 — Acceptance Criteria

Trạng thái kiểm tra hoàn thiện dự án ở phiên bản hiện tại **`v2.1.0 — Internal Bank Analyst Workbench`** (đã benchmark trên PaySim Full 6.36M giao dịch và nâng cấp quy trình vận hành cho chuyên viên ngân hàng).

## A. Data pipeline & Anti-Leakage

- [x] Có hướng dẫn tải và đặt dataset (`data/README.md`, đã có `data/raw/paysim.csv`).
- [x] Có preprocessing pipeline tái sử dụng (`backend/src/data/`).
- [x] Có temporal split không chồng lấn `step`.
- [x] Có leakage audit (`reports/leakage_audit.md` v2.0 + test chặn cột rò rỉ tự động).
- [x] Có feature schema version (`v2.0.0` tại `backend/src/behavioral/schema.py` — 37 tabular + 8×13 sequence).

## B. Behavioral analysis & Batch/Online Parity

- [x] Có account profile (`backend/src/behavioral/profiler.py`).
- [x] Có rolling windows (`1h`, `24h`, `7d`) cho cả người gửi và người nhận (`RecipientRollingState`).
- [x] Lưu và đọc `old_balance_org` trong DB (`transactions.old_balance_org`) kèm composite index `(recipient_id, step)`.
- [x] Có cold-start handling (`insufficient_history` + cảnh báo minh bạch).
- [x] Có test 1.000 dòng hỗn hợp (singleton + nhiều giao dịch + nhiều người gửi cùng người nhận + `old_balance_org`) và test qua DB đảm bảo khớp tuyệt đối batch vs online.

## C. AI models, Explainability & Business Metrics

- [x] XGBoost & GRU Autoencoder được train và verify trên PaySim full 6.36M (`paysim_full_v2`, Hybrid `F1 = 0.9985`, `Recall = 99.78%`, `Precision = 99.93%`).
- [x] Inference chạy độc lập notebook (`backend/src/models/inference.py`), không có điểm giả/fallback khi thiếu artifact (`503 MODEL_NOT_READY`).
- [x] Giải thích từng giao dịch bằng **Exact TreeSHAP** (`backend/src/models/explainer.py`, nhãn tiếng Việt cho đủ 37 đặc trưng).
- [x] Chỉ số nghiệp vụ ngân hàng (`compute_business_metrics`: `fraud_amount_recall`, `precision_at_k`) tích hợp vào `error_analysis.py`.
- [x] Error analysis (FP/FN, cold-start, amount tier) + 4 biểu đồ PNG trên PaySim gốc (`reports/error_analysis.md`, `reports/figures/`).

## D. Risk, Alert Triage & Responsible AI

- [x] Kết hợp 3 nguồn tín hiệu (XGBoost + GRU + 8 luật hành vi) với trọng số chọn trên tập Validation (`artifacts/risk_config.json`).
- [x] Tự động tạo hồ sơ `Alert` cho giao dịch `UNUSUAL` / `HIGH_RISK`.
- [x] Chống chấm điểm trùng bằng idempotency trên `transaction_id` (`409 DUPLICATE_TRANSACTION_CONFLICT` nếu khác nội dung).
- [x] Nhật ký quyết định chuyên viên **append-only** (`alert_decisions`: `SUSPICIOUS` / `FALSE_ALARM` / `NEEDS_REVIEW`), chặn cứng `CONFIRMED_FRAUD` và không tự động khóa tài khoản.
- [x] Chống ghi đè đồng thời bằng Optimistic Locking (`expected_version` → `409 VERSION_CONFLICT`).

## E. Backend, Database & Auth

- [x] FastAPI modular monolith (`backend/api/`) với 8 bảng ORM (`backend/database/models.py`) và Alembic migration (`0001_initial_fraud_schema.py`).
- [x] Xác thực Chuyên viên / Trưởng nhóm nội bộ (PBKDF2-SHA256 + token ký HMAC-SHA256 có hạn dùng + 2 vai trò demo 1 chạm).
- [x] Đầy đủ nhóm endpoint: `/health`, `/api/v1/auth/*`, `/api/v1/transactions/evaluate`, `/api/v1/alerts/*`, `/api/v1/accounts/*`.
- [x] Model load một lần duy nhất trong FastAPI lifespan.

## F. Frontend — FraudShield Analyst Workbench (`frontend/`)

- [x] Thanh điều hướng 4 tab cố định luôn hiển thị trên cùng (`Hàng đợi cảnh báo`, `Kiểm tra GD`, `Hồ sơ & Đồ thị`, `Lịch sử chấm điểm`).
- [x] Màn hình đăng nhập Chuyên viên nội bộ kèm 1 chạm tài khoản mẫu (`Chuyên viên` / `Trưởng nhóm`) và giữ đầy đủ tài khoản khách hàng mẫu.
- [x] Hàng đợi cảnh báo có KPI cards, bộ lọc trạng thái/mức độ, sắp xếp, hồ sơ chi tiết có biểu đồ **TreeSHAP**, lịch sử 2 phía Người gửi – Người nhận, form lưu quyết định chống xung đột phiên bản và nhật ký kiểm toán.
- [x] Bộ 6 đồ thị tương tác (Recharts) mô tả hành vi khách hàng và xu hướng rủi ro.
- [x] Giao diện tiếng Việt rõ ràng, thân thiện, giảm tối đa thuật ngữ khó hiểu; ẩn thông số kỹ thuật/JSON gọn trong mục mở rộng.

## G. Quality & Delivery

- [x] **36/36 `pytest` PASS** (unit + integration + end-to-end).
- [x] Frontend TypeScript (`tsc --noEmit`) & Vite production build **0 lỗi**.
- [x] Docker Compose 1-lệnh (`db` + `api` + `frontend`).
- [x] Không commit secrets, dataset nặng hoặc file trọng số chưa cấu hình.
