# Error Analysis & Visual Evaluation Report

> **Generated UTC:** 2027-01-01T09:04:57.641719+00:00  
> **Dataset Label:** `paysim_full_v2`  
> **Primary Detector Analyzed:** `hybrid_risk_engine` (threshold = `0.7907`)

## 1. Tổng quan kết quả Holdout Test

- **Tổng số giao dịch test:** `918,617` | **Số ca Fraud thật:** `4,006` (`0.4361%`)
- **Hybrid Outcomes:** `TP = 3997` | `FP = 3` | `FN = 9` | `TN = 914,608`
- **Tỷ lệ Cold-Start (`history_count == 0`):** Toàn tập test = `99.73%` | Trong nhóm FP = `100.00%` | Trong nhóm FN = `100.00%`

| Detector | Threshold | Precision | Recall | F1-score | PR-AUC | ROC-AUC | TP | FP | FN | Alert Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `xgboost_only` | 0.9974 | 0.9997 | 0.9930 | 0.9964 | 0.9998 | 1.0000 | 3978 | 1 | 28 | 0.43% |
| `gru_autoencoder_only` | 0.5000 | 0.5425 | 0.9715 | 0.6962 | 0.3982 | 0.9972 | 3892 | 3282 | 114 | 0.78% |
| `rules_only` | 0.5500 | 0.9968 | 0.4598 | 0.6293 | 0.8094 | 0.9813 | 1842 | 6 | 2164 | 0.20% |
| `hybrid_risk_engine` | 0.7907 | 0.9992 | 0.9978 | 0.9985 | 0.9996 | 1.0000 | 3997 | 3 | 9 | 0.44% |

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
| `CASH_IN` | 204,069 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.00% | 0.0019 |
| `CASH_OUT` | 310,302 | 2003 | 2001 | 2 | 2 | 0.9990 | 0.9990 | 0.65% | 0.0081 |
| `DEBIT` | 6,588 | 0 | 0 | 1 | 0 | 0.0000 | 0.0000 | 0.02% | 0.0094 |
| `PAYMENT` | 317,437 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.00% | 0.0012 |
| `TRANSFER` | 80,221 | 2003 | 1996 | 0 | 7 | 1.0000 | 0.9965 | 2.49% | 0.0370 |

### 3.2 Theo bậc giá trị giao dịch (`amount_bucket`)

| Amount Bucket | Total | Fraud | TP | FP | FN | Precision | Recall | Alert Rate | Mean Hybrid Score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `<10k` | 184,322 | 131 | 129 | 2 | 2 | 0.9847 | 0.9847 | 0.07% | 0.0024 |
| `10k-100k` | 333,692 | 656 | 656 | 1 | 0 | 0.9985 | 1.0000 | 0.20% | 0.0033 |
| `100k-500k` | 353,300 | 1282 | 1281 | 0 | 1 | 1.0000 | 0.9992 | 0.36% | 0.0051 |
| `500k-1M` | 28,092 | 568 | 568 | 0 | 0 | 1.0000 | 1.0000 | 2.02% | 0.0424 |
| `>=1M` | 19,211 | 1369 | 1363 | 0 | 6 | 1.0000 | 0.9956 | 7.09% | 0.0927 |

### 3.3 Theo độ dày lịch sử tài khoản (`history_bucket` — Cold-Start Check)

| History Bucket | Total | Fraud | TP | FP | FN | Precision | Recall | Alert Rate | Mean Hybrid Score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `0 (Cold-start)` | 916,182 | 3994 | 3985 | 3 | 9 | 0.9992 | 0.9977 | 0.44% | 0.0063 |
| `1-4 (Low)` | 2,435 | 12 | 12 | 0 | 0 | 1.0000 | 1.0000 | 0.49% | 0.2190 |

## 4. Top False Positives (Báo nhầm điểm cao nhất)

| Step | Account | Recipient | Type | Amount | History | XGB | GRU | Rule | Hybrid |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 380 | `C658860788` | `C1242980316` | `CASH_OUT` | 946.59 | 0 | 0.9970 | 0.9324 | 0.0000 | 0.8844 |
| 574 | `C391161543` | `C985940014` | `DEBIT` | 5,645.52 | 0 | 0.9959 | 0.8957 | 0.0000 | 0.8763 |
| 595 | `C838023946` | `C1230558522` | `CASH_OUT` | 20,288.31 | 0 | 0.9990 | 0.6588 | 0.3500 | 0.8661 |

## 5. Top False Negatives (Bỏ sót Fraud điểm thấp nhất)

| Step | Account | Recipient | Type | Amount | History | XGB | GRU | Rule | Hybrid |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 646 | `C724693370` | `C1909486199` | `TRANSFER` | 399,045.08 | 0 | 0.0006 | 0.1420 | 0.0000 | 0.0288 |
| 730 | `C1869569059` | `C1861208726` | `TRANSFER` | 7,316,255.05 | 0 | 0.5091 | 0.3705 | 0.2500 | 0.4554 |
| 425 | `C452586515` | `C1109166882` | `TRANSFER` | 9,585,040.37 | 0 | 0.6212 | 0.4118 | 0.2500 | 0.5422 |
| 387 | `C1294472700` | `C1325541393` | `CASH_OUT` | 0.00 | 0 | 0.8661 | 0.8225 | 0.0000 | 0.7708 |
| 586 | `C1198427314` | `C532935388` | `TRANSFER` | 10,000,000.00 | 0 | 0.9985 | 0.3277 | 0.2500 | 0.7895 |
| 586 | `C1303719003` | `C900608348` | `CASH_OUT` | 0.00 | 0 | 0.8930 | 0.8225 | 0.0000 | 0.7896 |
| 714 | `C131412689` | `C1846567377` | `TRANSFER` | 10,000,000.00 | 0 | 0.9989 | 0.3282 | 0.2500 | 0.7899 |
| 646 | `C19004745` | `C1806199534` | `TRANSFER` | 10,000,000.00 | 0 | 0.9989 | 0.3283 | 0.2500 | 0.7899 |
| 456 | `C1807237119` | `C1910239392` | `TRANSFER` | 10,000,000.00 | 0 | 0.9989 | 0.3308 | 0.2500 | 0.7904 |

## 6. Tóm tắt chẩn đoán tự động từ tập Test

- **Độ bao phủ lịch sử (Cold-Start):** `99.73%` giao dịch test có `history_count == 0` (`FP cold-start: 100.00%`, `FN cold-start: 100.00%`).
- **Cân bằng cảnh báo giả / bỏ sót:** `TP = 3997`, `FP = 3`, `FN = 9` trên tổng `4,006` ca fraud thật (ngưỡng `HIGH_RISK = 0.7907`).
- **Lưu ý diễn giải PaySim:** Các đặc trưng số dư trước giao dịch (`old_balance_org`, `is_emptying_account`) và hành vi quá khứ phía người nhận (`RecipientRollingState`) hoàn toàn hợp lệ trước giao dịch (không dùng `newbalanceOrig`/`newbalanceDest`/`oldbalanceDest`), tuy nhiên trong PaySim giả lập kịch bản gian lận có xu hướng rút cạn số dư nên cần theo dõi lại phân phối khi áp dụng dữ liệu thực tế.
- **Khuyến nghị bước tiếp theo:** Chạy train chính trên nhiều dữ liệu hơn (`2,000,000` dòng hoặc toàn bộ `6,362,620` dòng PaySim) để tập test có hàng nghìn ca fraud, giúp đường PR-Curve và ước lượng Precision/Recall ổn định thống kê hơn.
