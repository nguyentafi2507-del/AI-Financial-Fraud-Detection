# 16 — Demo, GitHub README & CV Preparation

## 1. Demo flow (3–5 phút trên Mobile App `http://localhost:3000`)

1. Giới thiệu bài toán, kiến trúc `backend/` + `frontend/` và giới hạn dataset synthetic.
2. Mở Bottom Sheet chọn một tài khoản giả lập (ví dụ `C0000008`).
3. Xem tab **Tổng quan** và tab **Đồ thị** với 6 biểu đồ mô tả (dòng tiền theo thời gian + Median/P90, cơ cấu loại GD, khung giờ 0h–23h, histogram độ lớn tiền, top người nhận).
4. Sang tab **Kiểm tra**, bấm kịch bản mẫu *Bình thường* → xem kết quả mức `Bình thường` (SVG Risk Gauge + Radar 5 trục).
5. Bấm kịch bản *Nghi ngờ lớn* (hoặc *Rút tiền gấp*) → giải thích `fraud_score` (XGBoost), `anomaly_score` (GRU), `rule_score` và các luật kích hoạt bằng tiếng Việt.
6. Xem khuyến nghị xử lý (Human-in-the-Loop), thử tài khoản `C_COLDSTART_0001` (Cold-start) và mở tab **Cảnh báo** để xem biểu đồ xu hướng rủi ro + lịch sử đã lưu trong PostgreSQL.
7. Nêu metric thực đo, limitations và hướng phát triển.

Không hard-code kết quả để giả vờ model inference. Các chip điền nhanh trên UI chỉ điền form đầu vào và luôn gọi API inference thật.

## 2. README GitHub nên có

- Project overview.
- Problem statement.
- Features.
- Architecture diagram.
- Dataset/source and limitations.
- Tech stack.
- Installation.
- How to run.
- API endpoints.
- Model methodology.
- Evaluation results.
- Screenshots/GIF.
- Limitations.
- Future work.
- License/credits.

## 3. Nội dung CV mẫu

Chỉ sử dụng sau khi đã triển khai và đo được kết quả thực tế:

**AI-Powered Financial Fraud Detection & Behavioral Anomaly Analysis**
- Built a hybrid transaction-risk assessment pipeline combining XGBoost, a GRU Autoencoder, and interpretable behavioral rules.
- Engineered account-level temporal features from historical transaction sequences while auditing data leakage.
- Developed a FastAPI backend (`backend/`) and a mobile-first React + TypeScript + Recharts web application (`frontend/`) for behavioral analytics charts, transaction risk evaluation, and alert history.
- Evaluated models using precision, recall, F1-score, and PR-AUC on a temporal holdout split.

Thay bằng metric thật sau khi có kết quả; không tự điền số liệu chưa đo.

## 4. Future work

- LLM-assisted explanation grounded only in structured model signals.
- Streaming ingestion and online profile updates.
- Model drift monitoring.
- Calibration and cost-sensitive threshold selection.
- Explainability using SHAP for XGBoost.
- More realistic datasets and external validation.
- Authentication/authorization and audit logging.
