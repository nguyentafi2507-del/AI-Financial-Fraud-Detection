# 04 — System Architecture

## 1. Kiến trúc tổng thể

MVP sử dụng **modular monolith**: một backend application có các module tách biệt. Không dùng microservices vì phạm vi và thời gian 4 tuần.

```mermaid
flowchart TD
    U[User / Demo Operator] --> UI["Mobile-First Web App (frontend/ — React + Vite + Recharts)"]
    UI --> API["FastAPI (backend/api/)"]
    API --> VALID[Request Validation]
    VALID --> FE["Behavioral Feature Extractor (backend/src/behavioral/)"]
    FE --> XGB[XGBoost Fraud Classifier]
    FE --> GRU[GRU Autoencoder]
    FE --> RULE[Rule Engine]
    XGB --> RISK[Risk Assessment Engine]
    GRU --> RISK
    RULE --> RISK
    RISK --> REC[Recommendation Engine]
    REC --> DB[(PostgreSQL)]
    RISK --> API
    API --> UI
```

## 2. Thành phần

### 2.1 Mobile-First Web App (`frontend/` — React + TypeScript + Vite + Tailwind CSS + Recharts)
Trách nhiệm:
- Chọn/xem tài khoản giả lập qua Bottom Sheet (có tìm kiếm & đánh dấu Cold-start).
- Trình bày 6 đồ thị mô tả hành vi & rủi ro tương tác (dòng tiền theo thời gian, cơ cấu loại GD, khung giờ 0h–23h, histogram độ lớn số tiền, top người nhận, radar 5 trục & xu hướng điểm rủi ro).
- Nhập hoặc điền nhanh giao dịch mẫu cần đánh giá.
- Gọi backend API hoàn toàn qua HTTP JSON (qua Vite dev proxy hoặc Nginx reverse proxy).
- Hiển thị `risk_score`, `fraud_score`, `anomaly_score`, `rule_score`, mức rủi ro, tín hiệu luật, lý do, khuyến nghị và lịch sử đánh giá bằng tiếng Việt.

Không đặt logic model hay trích xuất đặc trưng trực tiếp trong UI.

### 2.2 FastAPI
Trách nhiệm:
- Nhận request.
- Validate dữ liệu.
- Gọi application services.
- Trả response có cấu trúc.
- Xử lý exception và logging.

### 2.3 Behavioral Feature Extractor
Trách nhiệm:
- Lấy lịch sử trước thời điểm đánh giá.
- Tạo transaction-level và account-level features.
- Tạo sequence cho GRU.
- Xử lý account mới/lịch sử ngắn.
- Đảm bảo đúng feature schema.

### 2.4 XGBoost Classifier
Trả về fraud score cho giao dịch dựa trên feature vector.

### 2.5 GRU Autoencoder
Nhận chuỗi giao dịch trước đó và/hoặc chuỗi có giao dịch đang xét theo đúng quy ước training. Trả về reconstruction error/anomaly score.

### 2.6 Rule Engine
Kiểm tra các tín hiệu có thể giải thích:
- amount tăng cao so với baseline.
- số giao dịch trong cửa sổ thời gian tăng đột biến.
- recipient mới.
- nhiều giao dịch liên tiếp trong thời gian ngắn.

### 2.7 Risk Assessment Engine
Chuẩn hóa và tổng hợp model scores/rule signals thành risk score và risk level.

### 2.8 Recommendation Engine
Ánh xạ risk level và reasons thành hướng dẫn xử lý có kiểm soát.

### 2.9 PostgreSQL
Lưu:
- transaction records (demo/synthetic).
- account profile snapshots.
- risk assessments.
- alert reasons.
- model/version metadata.

## 3. Luồng inference chi tiết

1. Dashboard gửi request đánh giá giao dịch.
2. API kiểm tra kiểu dữ liệu, giá trị và account identifier.
3. Service truy xuất lịch sử trước thời điểm giao dịch.
4. Feature extractor tính behavioral features.
5. Model service gọi XGBoost và GRU.
6. Rule engine sinh flags.
7. Risk engine tổng hợp tín hiệu.
8. Recommendation engine tạo nội dung.
9. Persistence layer lưu kết quả.
10. API trả JSON cho dashboard.

## 4. Ranh giới trách nhiệm

| Module | Được phép | Không nên |
|---|---|---|
| Dashboard | Gọi API, trình bày | Train model, tính feature |
| API routes | Validate/dispatch | Chứa toàn bộ ML logic |
| Feature extractor | Tính feature từ history | Đọc dữ liệu tương lai |
| Model service | Load/predict | Tự sửa dữ liệu nguồn |
| Rule engine | Tạo rule flags | Tự tuyên bố fraud confirmed |
| Risk engine | Tổng hợp scores | Tự tạo dữ kiện không có |
| Recommendation | Ánh xạ reason sang action | Tự thực hiện hành động ngân hàng |
| Repository | Truy vấn/lưu DB | Chứa business decision |

## 5. Xử lý lỗi

- Account không tồn tại: trả 404 hoặc lỗi nghiệp vụ tương ứng.
- Lịch sử không đủ: dùng fallback profile và đánh dấu `insufficient_history`.
- Model không load được: trả lỗi server có log; không giả lập score.
- Feature schema sai: fail fast.
- Database lỗi: trả lỗi có kiểm soát; không báo lưu thành công.
- Request thiếu trường: 422 từ validation.

## 6. Triển khai

MVP chạy local bằng Docker Compose (`docker-compose.yml`, stack name `ai-financial-fraud-detection`):
- `db` (`postgres:16-alpine`, port `5432`)
- `api` (`backend/Dockerfile`, FastAPI + ML/DL, tự động bootstrap DB/demo seed qua `scripts/docker_entrypoint.py`, port `8000`)
- `frontend` (`frontend/Dockerfile`, React build chạy qua Nginx reverse proxy, port `3000`)

Model artifacts và dữ liệu được mount từ `./artifacts` và `./data`. Không commit dataset lớn và secrets vào Git.
