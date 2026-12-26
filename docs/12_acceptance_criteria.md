# 12 — Acceptance Criteria

Dự án chỉ được xem là hoàn thành MVP khi đáp ứng các tiêu chí dưới đây.

## A. Data pipeline

- [ ] Có hướng dẫn tải và đặt dataset.
- [ ] Có EDA notebook.
- [ ] Có preprocessing pipeline tái sử dụng.
- [ ] Có temporal split.
- [ ] Có leakage audit.
- [ ] Có feature schema version.

## B. Behavioral analysis

- [ ] Có account profile.
- [ ] Có rolling transaction count.
- [ ] Có amount statistics.
- [ ] Có recipient novelty/history feature.
- [ ] Có time gap feature.
- [ ] Có cold-start handling.
- [ ] Có test đảm bảo không dùng dữ liệu tương lai.

## C. AI models

- [ ] XGBoost được train và lưu artifact.
- [ ] GRU Autoencoder được train và lưu artifact.
- [ ] Inference chạy độc lập notebook.
- [ ] Có preprocessing artifacts.
- [ ] Có threshold configuration.
- [ ] Có Precision, Recall, F1, PR-AUC.
- [ ] Có model comparison.
- [ ] Có error analysis.

## D. Risk & recommendation

- [ ] Fraud score, anomaly score và rule signals được tạo.
- [ ] Risk score có công thức/weights được ghi lại.
- [ ] Risk thresholds được chọn từ validation.
- [ ] Risk levels có định nghĩa.
- [ ] Reasons gắn với signals thực tế.
- [ ] Recommendations không tự khẳng định fraud.
- [ ] Không có hành động tài chính tự động.

## E. Backend & database

- [ ] FastAPI chạy được.
- [ ] Có health endpoint.
- [ ] Có evaluate endpoint.
- [ ] Có account profile endpoint.
- [ ] Có assessment history endpoint.
- [ ] Validation và error handling.
- [ ] Assessment được lưu.
- [ ] Model load một lần theo vòng đời ứng dụng.

## F. Dashboard

- [ ] Có account/profile view.
- [ ] Có form đánh giá transaction.
- [ ] Hiển thị scores và risk level.
- [ ] Hiển thị reasons.
- [ ] Hiển thị recommendations.
- [ ] Hiển thị assessment history.

## G. Quality & delivery

- [ ] Unit tests.
- [ ] API integration tests.
- [ ] End-to-end smoke test.
- [ ] Docker Compose (nếu giữ trong scope).
- [ ] README setup/run.
- [ ] Architecture diagram.
- [ ] Demo scenario.
- [ ] GitHub không chứa secrets/dataset bị hạn chế.
- [ ] Limitations được công bố rõ.

## Điều kiện không được bỏ qua

Một dashboard đẹp không bù được:
- data leakage.
- đánh giá sai do random split không phù hợp.
- model không load được ngoài notebook.
- metric không được báo cáo.
- kết quả demo hard-code nhưng mô tả là model inference thật.
