# 03 — Project Roadmap (4 Weeks)

## Tổng quan

**Thời lượng:** 4 tuần  
**Khối lượng tham khảo:** 15–20 giờ/tuần  
**Chiến lược:** hoàn thiện pipeline end-to-end trước, sau đó cải thiện mô hình và giao diện.

Không bắt đầu bằng việc làm dashboard đẹp. Ưu tiên dữ liệu đúng, đánh giá đúng, inference chạy độc lập notebook.

## Milestone

| Tuần | Trọng tâm | Kết quả cuối tuần |
|---|---|---|
| 1 | Research, EDA, data pipeline, behavioral features | Dataset hiểu rõ, features không leakage, baseline rules |
| 2 | XGBoost + GRU Autoencoder | Hai model train/evaluate được, lưu artifacts |
| 3 | Backend, risk engine, database | API end-to-end và lưu kết quả |
| 4 | Dashboard, integration, tests, Docker, docs | MVP demo chạy từ đầu đến cuối |

---

## Week 1 — Data & Problem Understanding

### Mục tiêu
Hiểu dataset, xác định cách mô phỏng một giao dịch mới và xây dựng feature pipeline chỉ sử dụng lịch sử quá khứ.

### Công việc
- [ ] Đọc project overview, problem statement và dataset research.
- [ ] Tải PaySim và kiểm tra cấu trúc dữ liệu.
- [ ] Tạo `notebooks/01_eda.ipynb`.
- [ ] Kiểm tra missing values, duplicates, data types và fraud ratio.
- [ ] Phân tích transaction type và amount.
- [ ] Thực hiện leakage audit.
- [ ] Thiết kế temporal train/validation/test split.
- [ ] Tạo `notebooks/02_behavioral_analysis.ipynb`.
- [ ] Xây dựng account profile và behavioral features.
- [ ] Viết unit tests cho feature extractor.
- [ ] Tạo baseline rule engine đơn giản.

### Deliverables
- EDA notebook.
- Dataset report.
- Leakage audit.
- Feature definition document.
- Reproducible preprocessing/feature pipeline.
- Rule baseline.

### Definition of Done
- Có thể tạo features cho một giao dịch tại thời điểm T chỉ từ dữ liệu có trước T.
- Không dùng target hoặc cột hậu nghiệm làm input.
- Có kiểm tra bằng test cho ít nhất các trường hợp account mới, recipient mới và lịch sử ngắn.

---

## Week 2 — Machine Learning & Deep Learning

### Mục tiêu
Huấn luyện và đánh giá riêng biệt XGBoost và GRU Autoencoder.

### Công việc
- [ ] Xây dựng training pipeline XGBoost.
- [ ] Xử lý class imbalance trên training data.
- [ ] Chọn threshold trên validation set.
- [ ] Báo cáo Precision, Recall, F1, PR-AUC và confusion matrix.
- [ ] Chuẩn bị chuỗi giao dịch cho GRU Autoencoder.
- [ ] Xác định cách tạo sequence và padding/masking nếu cần.
- [ ] Train GRU Autoencoder chủ yếu trên normal sequences.
- [ ] Tính reconstruction error.
- [ ] Chọn anomaly threshold bằng validation data.
- [ ] Đánh giá anomaly detector bằng nhãn fraud như một phép đánh giá tham khảo.
- [ ] Lưu model, preprocessing objects, feature schema và thresholds.
- [ ] Tạo module inference độc lập notebook.

### Deliverables
- XGBoost model artifact.
- GRU Autoencoder artifact.
- Training/evaluation reports.
- Threshold configuration.
- Inference modules.

### Definition of Done
- Có thể load model từ artifact và dự đoán mà không chạy lại notebook.
- Có baseline so sánh.
- Có giải thích cách chọn threshold.
- Có lưu phiên bản feature schema/model.

---

## Week 3 — Backend, Risk Engine & Database

### Mục tiêu
Kết nối các model thành một hệ thống đánh giá giao dịch.

### Công việc
- [ ] Tạo FastAPI application.
- [ ] Thiết kế request/response schemas.
- [ ] Tạo endpoint health check.
- [ ] Tạo endpoint đánh giá giao dịch.
- [ ] Tạo endpoint lấy lịch sử đánh giá.
- [ ] Viết service load model và feature pipeline.
- [ ] Tích hợp XGBoost inference.
- [ ] Tích hợp GRU anomaly inference.
- [ ] Tích hợp rule engine.
- [ ] Viết risk assessment engine.
- [ ] Viết recommendation engine dạng template.
- [ ] Tạo PostgreSQL schema.
- [ ] Lưu transaction, profile snapshot và risk assessment.
- [ ] Viết API integration tests.

### Deliverables
- FastAPI backend.
- PostgreSQL schema/models.
- Risk engine.
- Alert/recommendation response.
- API documentation qua OpenAPI/Swagger.
- Integration tests.

### Definition of Done
- Một request hợp lệ có thể đi qua toàn bộ pipeline và trả về risk assessment.
- Request không hợp lệ trả lỗi có cấu trúc.
- Kết quả có thể được lưu và truy vấn lại.
- Nếu model artifact thiếu, ứng dụng báo lỗi rõ ràng, không âm thầm trả điểm giả.

---

## Week 4 — Dashboard, Integration & Release

### Mục tiêu
Hoàn thiện trải nghiệm demo, kiểm thử và đóng gói.

### Công việc
- [x] Tạo Mobile-First Web App (`frontend/` — React + TypeScript + Vite + Tailwind CSS + Recharts, 100% tiếng Việt).
- [x] Hiển thị account behavioral profile kèm 6 đồ thị mô tả tương tác.
- [x] Tạo form nhập giao dịch giả lập (kèm 3 kịch bản mẫu điền nhanh).
- [x] Hiển thị fraud score, anomaly score, risk score (SVG Risk Gauge + Radar 5 trục).
- [x] Hiển thị rule signals và lý do cảnh báo.
- [x] Hiển thị khuyến nghị xử lý (Human-in-the-Loop).
- [x] Hiển thị lịch sử đánh giá & xu hướng điểm rủi ro.
- [x] Chạy end-to-end tests (`25/25 pytest` passed).
- [x] Kiểm tra edge cases và lỗi API/database.
- [x] Đo inference latency cơ bản (`median = 18.73 ms`, `p95 = 20.31 ms`).
- [x] Tạo `backend/Dockerfile`, `frontend/Dockerfile` và `docker-compose.yml` 1-lệnh.
- [x] Viết README hướng dẫn setup/run và architecture diagram.
- [ ] Chạy huấn luyện, đánh giá & error analysis đầy đủ trên `data/raw/paysim.csv` gốc.
- [ ] Chuẩn bị demo script, screenshots và cập nhật số liệu PaySim thật.
- [ ] Rà soát GitHub repository & gắn tag release `v1.0.0`.

### Deliverables
- Dashboard hoạt động.
- Docker Compose chạy được.
- Test report.
- README hoàn chỉnh.
- Demo scenario.
- GitHub-ready repository.

### Definition of Done
- Người khác có thể làm theo README để chạy demo.
- Một giao dịch có thể được đánh giá từ dashboard.
- Kết quả có lý do và khuyến nghị.
- Test suite chính chạy thành công.
- Có báo cáo metric và giới hạn rõ ràng.

---

## Nếu chỉ có 3 tuần

Giữ lại:
- XGBoost.
- GRU Autoencoder ở quy mô sequence nhỏ.
- Behavioral features cốt lõi.
- FastAPI.
- Risk engine.
- Dashboard đơn giản.
- Tests cho data leakage, model inference và API.

Giảm:
- Dashboard chỉ cần 2–3 trang.
- Không làm LLM.
- Không làm authentication.
- Không triển khai cloud.
- Có thể dùng SQLite trong giai đoạn tích hợp nếu PostgreSQL làm chậm tiến độ, nhưng cần ghi rõ thay đổi.

Không cắt:
- Temporal split.
- Leakage audit.
- Evaluation.
- Kiểm thử end-to-end tối thiểu.

## Thứ tự ưu tiên

**P0 — Bắt buộc:** data pipeline, behavioral features, XGBoost, GRU Autoencoder, risk engine, API, tests.

**P1 — Nên có:** PostgreSQL, Mobile-First Frontend (`frontend/`), Docker Compose, model comparison, latency report.

**P2 — Để sau:** LLM, MLflow, authentication nâng cao, cloud deployment, streaming/Kafka.
