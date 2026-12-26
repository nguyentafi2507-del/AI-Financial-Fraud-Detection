# 11 — Testing & Model Evaluation

## 1. Data tests

- Kiểm tra required columns.
- Kiểm tra dtype.
- Kiểm tra nulls và invalid values.
- Kiểm tra duplicate transaction IDs nếu có.
- Kiểm tra step ordering.
- Kiểm tra feature pipeline không sử dụng tương lai.
- Kiểm tra target không xuất hiện trong feature matrix.

## 2. Feature tests

- Account mới.
- Lịch sử ngắn.
- Recipient mới/cũ.
- Rolling window boundaries.
- Nhiều transaction cùng step.
- Amount bằng 0.
- Missing/unknown transaction type.
- Sequence ngắn hơn N.
- Feature ordering đúng với training schema.

## 3. Model tests

- Artifact load thành công.
- Input shape đúng.
- Output hữu hạn, không NaN/Inf.
- Prediction trả đúng số lượng.
- Preprocessing version khớp model.
- Threshold được load đúng.
- Không train/test leakage.

## 4. API tests

- Health check.
- Valid evaluation request.
- Missing fields.
- Invalid amount.
- Invalid transaction type.
- Unknown account.
- Model artifact missing.
- Database unavailable.
- Assessment persistence.
- Assessment history retrieval.

## 5. End-to-end test

Một kịch bản tối thiểu:
1. Nạp một account và lịch sử synthetic.
2. Tạo profile.
3. Gửi một giao dịch mới.
4. API tạo features.
5. XGBoost, GRU và rules chạy.
6. Risk engine trả kết quả.
7. Recommendation engine tạo reasons/actions.
8. DB lưu assessment.
9. Dashboard hiển thị kết quả.

## 6. Metrics

### Supervised classifier
- Precision = TP / (TP + FP)
- Recall = TP / (TP + FN)
- F1-score = harmonic mean của precision và recall
- PR-AUC = diện tích dưới Precision-Recall curve

### Anomaly detector
- Reconstruction error distribution.
- Threshold.
- Precision/Recall/F1 khi đối chiếu nhãn fraud.
- PR-AUC/ROC-AUC nếu phù hợp với cách đánh giá.

### System
- API latency (median và p95 nếu đủ mẫu).
- Model inference latency.
- Error rate.
- DB persistence success.
- Startup/model loading time.

## 7. Evaluation protocol

- Dùng temporal split.
- Fit scaler/encoder trên training data.
- Chọn threshold trên validation.
- Chỉ báo cáo test sau khi quyết định mô hình/threshold.
- Báo cáo số lượng positive cases trong từng split.
- Không điều chỉnh model dựa trên test score.
- So sánh các mô hình trên cùng test set.

## 8. Error analysis

Phân tích:
- False positives: giao dịch hợp lệ bị cảnh báo.
- False negatives: fraud bị bỏ sót.
- Cold-start accounts.
- Account có lịch sử không đại diện.
- Transaction type hiếm.
- Amount cực trị.
- Sequence quá ngắn hoặc bất thường.

## 9. Báo cáo tối thiểu

Một báo cáo tốt cần có:
- dataset/split description.
- feature list.
- leakage checks.
- model configuration.
- threshold selection.
- metrics.
- confusion matrix.
- model comparison.
- limitations.
