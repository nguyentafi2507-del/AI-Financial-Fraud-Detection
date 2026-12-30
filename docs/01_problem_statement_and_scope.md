# 01 — Problem Statement, Objectives & Scope

## 1. Problem statement

Các giao dịch gian lận có thể không chỉ thể hiện qua một giá trị tiền lớn. Một giao dịch có thể đáng ngờ vì khác với lịch sử của tài khoản: số tiền tăng đột biến, phát sinh người nhận mới, tần suất chuyển tiền tăng nhanh hoặc loại giao dịch thay đổi bất thường.

Bài toán của dự án là xây dựng hệ thống hỗ trợ phát hiện:
- **Known-pattern fraud:** giao dịch có đặc điểm tương tự các giao dịch gian lận đã biết.
- **Behavioral anomaly:** giao dịch khác đáng kể so với hành vi quá khứ của tài khoản.
- **Rule violations/signals:** giao dịch kích hoạt các quy tắc cảnh báo được định nghĩa.

Ba khái niệm trên có liên quan nhưng không đồng nghĩa.

## 2. Mục tiêu cụ thể

1. Xử lý dữ liệu giao dịch theo trình tự thời gian.
2. Tạo đặc trưng hành vi theo tài khoản.
3. Huấn luyện một mô hình supervised XGBoost.
4. Huấn luyện GRU Autoencoder trên chuỗi giao dịch bình thường.
5. Xây dựng rule engine.
6. Kết hợp đầu ra thành risk assessment.
7. Cung cấp API và dashboard.
8. Đánh giá chất lượng mô hình và độ tin cậy của pipeline.

## 3. In-scope — bắt buộc trong MVP

- PaySim dataset.
- Batch/history-based evaluation.
- Account-level behavioral features.
- XGBoost classifier.
- GRU Autoencoder anomaly detector.
- Rule-based signals.
- Risk score và risk levels.
- Template-based explanations/recommendations.
- FastAPI (`backend/api/`).
- Mobile-First Web App / PWA ưu tiên đồ thị (React + TypeScript + Vite + Tailwind CSS + Recharts tại `frontend/`).
- PostgreSQL (kèm hỗ trợ SQLite cho test/local).
- Unit/integration tests cơ bản.
- Docker Compose.
- README, kiến trúc và hướng dẫn chạy.

## 4. Out-of-scope — không làm trong 4 tuần

- Kết nối ngân hàng hoặc ví điện tử thật.
- Tích hợp cổng thanh toán thật.
- Streaming infrastructure như Kafka.
- Tự động chặn giao dịch/khóa tài khoản.
- Tự động hoàn tiền.
- Kết luận pháp lý về gian lận.
- Phát hiện mọi hình thức phishing/social engineering.
- Triển khai production cho tổ chức tài chính.
- LLM agent tự ra quyết định.
- Mobile application.
- Multi-tenant authentication hoàn chỉnh.

## 5. Định nghĩa thuật ngữ

| Thuật ngữ | Ý nghĩa trong project |
|---|---|
| Fraud | Giao dịch được dataset gán nhãn là gian lận |
| Anomaly | Giao dịch có biểu hiện khác thường so với baseline |
| Fraud score | Điểm đầu ra của classifier; không mặc định là xác suất đã calibration |
| Anomaly score | Mức sai khác/reconstruction error của autoencoder |
| Risk score | Điểm tổng hợp nhiều tín hiệu theo công thức đã xác định |
| Alert | Cảnh báo để người dùng kiểm tra thêm |
| Confirmed fraud | Chỉ dùng khi có nguồn xác nhận đáng tin cậy; không suy ra từ model score |

## 6. Câu hỏi nghiên cứu

- Behavioral features có giúp tăng khả năng phát hiện so với chỉ dùng transaction-level features không?
- XGBoost hoạt động thế nào trên dữ liệu mất cân bằng?
- GRU Autoencoder có phát hiện được các chuỗi giao dịch khác thường không?
- Kết hợp supervised score, anomaly score và rules có cải thiện kết quả không?
- Hệ thống có thể giải thích được vì sao giao dịch bị cảnh báo không?

## 7. Giả thuyết cần kiểm chứng

Không mặc định mô hình hybrid tốt hơn từng mô hình riêng lẻ. Cần thực nghiệm và báo cáo:
- XGBoost only.
- GRU anomaly score only (đánh giá như detector).
- Rule engine only.
- Hybrid combination.

Nếu hybrid không cải thiện metric, hãy trình bày kết quả trung thực và phân tích nguyên nhân.
