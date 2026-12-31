# Error Analysis & Visual Evaluation Report

> **Generated UTC:** 2026-12-31T07:03:03.084285+00:00  
> **Dataset Label:** `paysim_500k_v2`  
> **Primary Detector Analyzed:** `hybrid_risk_engine` (threshold = `0.6962`)

## 1. Tổng quan kết quả Holdout Test

- **Tổng số giao dịch test:** `58,869` | **Số ca Fraud thật:** `13` (`0.0221%`)
- **Hybrid Outcomes:** `TP = 9` | `FP = 2` | `FN = 4` | `TN = 58,854`
- **Tỷ lệ Cold-Start (`history_count == 0`):** Toàn tập test = `99.99%` | Trong nhóm FP = `100.00%` | Trong nhóm FN = `100.00%`

| Detector | Threshold | Precision | Recall | F1-score | PR-AUC | ROC-AUC | TP | FP | FN | Alert Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `xgboost_only` | 0.8140 | 0.9000 | 0.6923 | 0.7826 | 0.8110 | 0.9983 | 9 | 1 | 4 | 0.02% |
| `gru_autoencoder_only` | 0.5000 | 0.2857 | 0.6154 | 0.3902 | 0.2503 | 0.9499 | 8 | 20 | 5 | 0.05% |
| `rules_only` | 0.6000 | 0.2414 | 0.5385 | 0.3333 | 0.2487 | 0.9153 | 7 | 22 | 6 | 0.05% |
| `hybrid_risk_engine` | 0.6962 | 0.8182 | 0.6923 | 0.7500 | 0.7780 | 0.9626 | 9 | 2 | 4 | 0.02% |

## 2. Biểu đồ đánh giá mô hình

### 2.1 Precision-Recall & ROC Curves
![Precision-Recall and ROC Curves](figures/pr_roc_curves.png)

### 2.2 Confusion Matrices (4 Detectors)
![Confusion Matrices](figures/confusion_matrices.png)

### 2.3 GRU Autoencoder Reconstruction Error Distribution
![GRU Reconstruction Error](figures/gru_reconstruction_error.png)

### 2.4 Hybrid Error Analysis Breakdown (FP / FN)
![Error Analysis Breakdown](figures/error_analysis_breakdown.png)

## 3. Phân tích lỗi chi tiết (Error Analysis Slices)

### 3.1 Theo loại giao dịch (`transaction_type`)

| Transaction Type | Total | Fraud | TP | FP | FN | Precision | Recall | Alert Rate | Mean Hybrid Score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `CASH_IN` | 13,581 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.00% | 0.0378 |
| `CASH_OUT` | 22,560 | 7 | 4 | 2 | 3 | 0.6667 | 0.5714 | 0.03% | 0.0403 |
| `DEBIT` | 464 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.00% | 0.0389 |
| `PAYMENT` | 17,744 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.00% | 0.0205 |
| `TRANSFER` | 4,520 | 6 | 5 | 0 | 1 | 1.0000 | 0.8333 | 0.11% | 0.0521 |

### 3.2 Theo bậc giá trị giao dịch (`amount_bucket`)

| Amount Bucket | Total | Fraud | TP | FP | FN | Precision | Recall | Alert Rate | Mean Hybrid Score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `<10k` | 12,655 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.00% | 0.0232 |
| `10k-100k` | 20,043 | 2 | 2 | 2 | 0 | 0.5000 | 1.0000 | 0.02% | 0.0325 |
| `100k-500k` | 23,983 | 5 | 2 | 0 | 3 | 1.0000 | 0.4000 | 0.01% | 0.0395 |
| `500k-1M` | 1,634 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.00% | 0.0644 |
| `>=1M` | 554 | 6 | 5 | 0 | 1 | 1.0000 | 0.8333 | 0.90% | 0.0780 |

### 3.3 Theo độ dày lịch sử tài khoản (`history_bucket` — Cold-Start Check)

| History Bucket | Total | Fraud | TP | FP | FN | Precision | Recall | Alert Rate | Mean Hybrid Score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `0 (Cold-start)` | 58,862 | 13 | 9 | 2 | 4 | 0.8182 | 0.6923 | 0.02% | 0.0347 |
| `1-4 (Low)` | 7 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.00% | 0.2480 |

## 4. Top False Positives (Báo nhầm điểm cao nhất)

| Step | Account | Recipient | Type | Amount | History | XGB | GRU | Rule | Hybrid |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 20 | `C395012372` | `C399955527` | `CASH_OUT` | 35,023.06 | 0 | 0.8040 | 0.5715 | 0.6000 | 0.7371 |
| 19 | `C227052293` | `C654506849` | `CASH_OUT` | 31,675.57 | 0 | 0.8040 | 0.5352 | 0.6000 | 0.7298 |

## 5. Top False Negatives (Bỏ sót Fraud điểm thấp nhất)

| Step | Account | Recipient | Type | Amount | History | XGB | GRU | Rule | Hybrid |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 19 | `C149845822` | `C1200316948` | `CASH_OUT` | 122,101.57 | 0 | 0.0408 | 0.0002 | 0.0000 | 0.0286 |
| 19 | `C416779475` | `C380259496` | `TRANSFER` | 10,000,000.00 | 0 | 0.4599 | 0.1038 | 0.2500 | 0.3677 |
| 19 | `C1993475473` | `C1832323051` | `CASH_OUT` | 161,939.36 | 0 | 0.8040 | 0.1830 | 0.6000 | 0.6594 |
| 19 | `C681501417` | `C447183071` | `CASH_OUT` | 143,660.11 | 0 | 0.8074 | 0.3979 | 0.3500 | 0.6798 |

## 6. Tóm tắt chẩn đoán tự động từ tập Test

- **Độ bao phủ lịch sử (Cold-Start):** `99.99%` giao dịch test có `history_count == 0` (`FP cold-start: 100.00%`, `FN cold-start: 100.00%`).
- **Cân bằng cảnh báo giả / bỏ sót:** `TP = 9`, `FP = 2`, `FN = 4` trên tổng `13` ca fraud thật (ngưỡng `HIGH_RISK = 0.6962`).
- **Lưu ý diễn giải PaySim:** Các đặc trưng số dư trước giao dịch (`old_balance_org`, `is_emptying_account`) và hành vi quá khứ phía người nhận (`RecipientRollingState`) hoàn toàn hợp lệ trước giao dịch (không dùng `newbalanceOrig`/`newbalanceDest`/`oldbalanceDest`), tuy nhiên trong PaySim giả lập kịch bản gian lận có xu hướng rút cạn số dư nên cần theo dõi lại phân phối khi áp dụng dữ liệu thực tế.
- **Khuyến nghị bước tiếp theo:** Chạy train chính trên nhiều dữ liệu hơn (`2,000,000` dòng hoặc toàn bộ `6,362,620` dòng PaySim) để tập test có hàng nghìn ca fraud, giúp đường PR-Curve và ước lượng Precision/Recall ổn định thống kê hơn.
