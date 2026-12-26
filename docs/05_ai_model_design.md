# 05 — AI Model Design

## 1. Hybrid detection strategy

Dự án kết hợp ba nhóm tín hiệu:

1. **XGBoost:** supervised classification, học từ nhãn `isFraud`.
2. **GRU Autoencoder:** unsupervised/semi-supervised sequence anomaly detection, học mẫu chuỗi giao dịch bình thường.
3. **Rule Engine:** tín hiệu nghiệp vụ dễ giải thích.

Không giả định ba thành phần có cùng thang đo. Cần chuẩn hóa và chọn threshold trên validation set.

## 2. XGBoost Fraud Classifier

### Input
Transaction-level và behavioral features được định nghĩa trong `06_behavioral_features.md`.

### Target
`isFraud`.

### Quy trình
1. Tạo temporal train/validation/test split.
2. Fit preprocessing chỉ trên train.
3. Xử lý class imbalance bằng class weights/`scale_pos_weight` hoặc chiến lược phù hợp.
4. Train XGBoost.
5. Chọn threshold bằng validation set.
6. Đánh giá cuối cùng trên test set.
7. Lưu model và feature schema.

### Metrics
- Precision.
- Recall.
- F1-score.
- PR-AUC.
- Confusion matrix.
- Fraud prevalence.

Accuracy chỉ là metric phụ.

### Lưu ý
- Không dùng `isFraud` làm input.
- Không dùng `isFlaggedFraud` làm input mặc định.
- Không dùng cột hậu nghiệm.
- `predict_proba` không đồng nghĩa xác suất đã calibration. Nếu cần gọi là probability đáng tin cậy, phải calibration và kiểm tra calibration.

## 3. GRU Autoencoder

### Ý tưởng
Một chuỗi giao dịch thể hiện hành vi theo thời gian. GRU có thể học quan hệ tuần tự; autoencoder cố gắng tái tạo chuỗi đầu vào.

```mermaid
flowchart LR
    A[Past N Transactions] --> B[Sequence Features]
    B --> C[GRU Encoder]
    C --> D[Latent Representation]
    D --> E[GRU Decoder]
    E --> F[Reconstructed Sequence]
    B --> G[Reconstruction Error]
    F --> G
    G --> H[Anomaly Score]
```

### Training strategy
- Xác định sequence length N sau EDA.
- Tạo sequences theo account và thời gian.
- Ưu tiên train trên sequences bình thường (label không fraud).
- Tách temporal train/validation/test.
- Fit normalization trên training data.
- Tính reconstruction error trên validation.
- Chọn threshold theo mục tiêu false positive/recall.
- Đánh giá trên test.

### Sequence feature gợi ý
- normalized amount / log amount.
- transaction type encoding.
- time gap.
- recipient novelty hoặc recipient count signal nếu được định nghĩa nhất quán.
- transaction frequency context.

### Reconstruction error
Có thể dùng mean squared error trên các feature đã chuẩn hóa, nhưng cần cân nhắc:
- feature scale.
- categorical encoding.
- padding/masking.
- các feature có mức độ quan trọng khác nhau.

Không gộp categorical và continuous error một cách tùy tiện. Ghi rõ cách tính trong báo cáo.

### Inference design
Quy định rõ model nhận:
- N giao dịch lịch sử gần nhất để tạo context; và
- giao dịch đang đánh giá được nối vào chuỗi hay được đánh giá riêng.

Cách tạo chuỗi lúc training phải giống lúc inference. Không để model nhìn thấy giao dịch tương lai.

## 4. Rule Engine

Mỗi rule trả về:
- `rule_id`
- `triggered`
- `severity`
- `observed_value`
- `baseline_value` (nếu có)
- `message_key`

Ví dụ rule:
- `AMOUNT_ABOVE_ACCOUNT_BASELINE`
- `NEW_RECIPIENT`
- `HIGH_TRANSACTION_FREQUENCY`
- `SHORT_INTERVAL_REPEATED_TRANSFERS`

Ngưỡng ban đầu chỉ là heuristic; chọn/điều chỉnh bằng validation và phân tích nghiệp vụ.

## 5. Risk Assessment Engine

Một công thức khởi đầu có thể là:

`risk_score = w1 * fraud_score + w2 * anomaly_score + w3 * rule_score`

Trong đó:
- các score phải được đưa về thang [0, 1] bằng phương pháp được mô tả.
- `w1 + w2 + w3 = 1`.
- weights là hyperparameters cần chọn trên validation.
- không coi công thức này là xác suất fraud.

Không dùng trọng số tùy ý rồi tuyên bố khoa học. Hãy so sánh vài cấu hình và báo cáo validation results.

### Risk levels
Ngưỡng phải được chọn trên validation set:
- `NORMAL`
- `UNUSUAL`
- `HIGH_RISK`

`CONFIRMED_FRAUD` không được gán chỉ vì model score cao. Chỉ dùng nếu có quy trình xác nhận độc lập; MVP có thể không hỗ trợ trạng thái này.

## 6. Model comparison

Bắt buộc báo cáo:
- XGBoost only.
- GRU anomaly detector only.
- Rules only.
- Hybrid.

So sánh cùng test split, cùng định nghĩa positive class và threshold selection protocol.

## 7. Artifact management

Ví dụ artifact cần lưu:
- model file.
- scaler/encoder.
- ordered feature list.
- sequence length.
- anomaly threshold.
- risk thresholds/weights.
- training metadata.
- dataset/split version.
- library versions.

Không chỉ lưu model weights mà bỏ quên preprocessing.
