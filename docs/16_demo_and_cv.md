# 16 — Demo, GitHub README & CV Preparation

## 1. Demo flow (3–5 phút)

1. Giới thiệu bài toán và giới hạn dataset synthetic.
2. Chọn một account giả lập.
3. Xem behavioral profile.
4. Nhập giao dịch bình thường.
5. Hiển thị kết quả risk assessment.
6. Nhập giao dịch có một vài tín hiệu bất thường.
7. Giải thích fraud score, anomaly score và rule signals.
8. Xem recommendations và assessment history.
9. Nêu metric, limitations và hướng phát triển.

Không hard-code kết quả để giả vờ model inference. Nếu có demo fixtures, phải ghi rõ đó là dữ liệu mẫu.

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
- Developed a FastAPI backend and Streamlit dashboard for transaction assessment, risk explanations, and alert history.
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
