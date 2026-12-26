# 13 — Implementation Checklist: Start Coding

Checklist này giúp bắt đầu code theo thứ tự, tránh tạo quá nhiều file rỗng ngay từ đầu.

## Phase 0 — Project setup

- [ ] Tạo GitHub repository.
- [ ] Tạo project directory.
- [ ] Tạo `.venv`.
- [ ] Cài dependencies tối thiểu.
- [ ] Tạo `.gitignore`.
- [ ] Tạo `README.md`.
- [ ] Tạo `data/README.md`.
- [ ] Tạo thư mục theo repository structure.
- [ ] Commit tài liệu planning đầu tiên.

## Phase 1 — Data foundation

- [ ] Download PaySim.
- [ ] Xác nhận tên file và columns.
- [ ] Viết data loader.
- [ ] Viết schema validation.
- [ ] Viết EDA notebook.
- [ ] Tạo temporal split.
- [ ] Viết leakage audit report.
- [ ] Viết tests cho preprocessing.

## Phase 2 — Behavioral features

- [ ] Chốt feature schema.
- [ ] Viết account profiler.
- [ ] Viết rolling feature extractor.
- [ ] Viết sequence builder.
- [ ] Viết cold-start behavior.
- [ ] Viết feature tests.
- [ ] Kiểm tra training/inference parity.

## Phase 3 — Models

- [ ] Train XGBoost baseline.
- [ ] Evaluate XGBoost.
- [ ] Train GRU Autoencoder.
- [ ] Evaluate anomaly score.
- [ ] So sánh model-only baselines.
- [ ] Chọn thresholds trên validation.
- [ ] Lưu artifacts.
- [ ] Viết inference wrappers.
- [ ] Test artifact loading.

## Phase 4 — Risk engine

- [ ] Implement rules.
- [ ] Chuẩn hóa model outputs.
- [ ] Chọn fusion weights.
- [ ] Chọn risk thresholds.
- [ ] Implement risk levels.
- [ ] Implement reason mapping.
- [ ] Implement recommendation templates.
- [ ] Test edge cases.

## Phase 5 — API & database

- [ ] Tạo database connection.
- [ ] Tạo models/schema.
- [ ] Tạo repositories.
- [ ] Tạo Pydantic schemas.
- [ ] Tạo model service.
- [ ] Tạo evaluate endpoint.
- [ ] Tạo profile endpoint.
- [ ] Tạo history endpoint.
- [ ] Test API.

## Phase 6 — Dashboard

- [ ] Tạo Streamlit app.
- [ ] Kết nối API.
- [ ] Tạo profile page.
- [ ] Tạo transaction input.
- [ ] Tạo risk result view.
- [ ] Tạo history view.
- [ ] Xử lý API errors.

## Phase 7 — Release

- [ ] Chạy test suite.
- [ ] Chạy end-to-end scenario.
- [ ] Đo latency.
- [ ] Viết Dockerfile.
- [ ] Viết docker-compose.
- [ ] Viết README cuối.
- [ ] Thêm architecture diagram.
- [ ] Chuẩn bị screenshots/demo.
- [ ] Kiểm tra secrets và data policy.
- [ ] Tag release `v1.0.0`.

## Nguyên tắc

Mỗi phase phải có một kết quả chạy/kiểm chứng được trước khi chuyển sang phase tiếp theo. Không tạo hàng loạt module phức tạp trước khi feature schema và data contract được chốt.
