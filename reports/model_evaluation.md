# Baseline Model Evaluation Report

> **Generated UTC:** 2027-01-01T09:01:59.732764+00:00  
> **Dataset Source Label:** `paysim_full_v2`  
> **Pipeline Runtime:** 414.89s

## 1. Dataset & Temporal Split Summary

- **File:** `paysim.csv` (SHA-256 prefix: `16910f90577b0d98`)
- **Total rows:** 6,362,620 | **Fraud count:** 8,213 (0.13%)
- **Unique accounts:** 6,353,307 | **Unique recipients:** 2,722,362
- **Step range:** `1` → `743`
- **Temporal cutoffs:** `train_end_step = 323`, `val_end_step = 378` (zero step overlap between splits)

| Split | Rows | Step Range | Positive (Fraud) | Prevalence |
|---|---:|---|---:|---:|
| `train` | 4,463,587 | 1–323 | 3,643 | 0.08% |
| `val` | 980,416 | 324–378 | 564 | 0.06% |
| `test` | 918,617 | 379–743 | 4,006 | 0.44% |

## 2. Model Comparison on Holdout Test Split

Tất cả 4 cấu hình được đánh giá trên **cùng tập test theo thời gian**, với threshold chọn hoàn toàn trên tập validation (không điều chỉnh theo tập test).

| Detector | Threshold | Precision | Recall | F1-score | PR-AUC | ROC-AUC | TP | FP | FN | Alert Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `xgboost_only` | 0.9974 | 0.9997 | 0.9930 | 0.9964 | 0.9998 | 1.0000 | 3978 | 1 | 28 | 0.43% |
| `gru_autoencoder_only` | 0.5000 | 0.5425 | 0.9715 | 0.6962 | 0.3982 | 0.9972 | 3892 | 3282 | 114 | 0.78% |
| `rules_only` | 0.5500 | 0.9968 | 0.4598 | 0.6293 | 0.8094 | 0.9813 | 1842 | 6 | 2164 | 0.20% |
| `hybrid_risk_engine` | 0.7907 | 0.9992 | 0.9978 | 0.9985 | 0.9996 | 1.0000 | 3997 | 3 | 9 | 0.44% |

## 3. Model & Risk Fusion Configuration

### XGBoost Fraud Classifier
- **Schema version:** `2.0.0`
- **scale_pos_weight (train only):** `100.000`
- **Best iteration:** `239`
- **Validation-selected threshold:** `0.9974` (`validation_max_f1`)
- **Probability calibrated:** `False`

### GRU Sequence Autoencoder
- **Sequence length:** `8` | **Normal train sequences:** `1,500,000`
- **Reconstruction loss formula:** `0.70 * masked_continuous_mse + 0.30 * masked_categorical_mse`
- **Normalization mode:** `log10_sigmoid` (scale=`0.4785`)
- **Validation raw threshold:** `0.011239` (`validation_max_f1_on_reconstruction_error`)
- **Validation normal error stats:** median=`0.00001`, p95=`0.00007`, p99=`0.00037`

### Risk Fusion Weights (Validation Grid Search)
- **Selected weights:** `w_fraud=0.7`, `w_anomaly=0.2`, `w_rules=0.1`
- **Thresholds:** `UNUSUAL >= 0.5140`, `HIGH_RISK >= 0.7907`

| w_fraud | w_anomaly | w_rules | Val PR-AUC | Val F1 | Val Precision | Val Recall |
|---:|---:|---:|---:|---:|---:|---:|
| 0.60 | 0.25 | 0.15 | 0.9993 | 0.9982 | 0.9965 | 1.0000 |
| 0.50 | 0.30 | 0.20 | 0.9993 | 0.9973 | 0.9947 | 1.0000 |
| 0.50 | 0.20 | 0.30 | 0.9992 | 0.9982 | 0.9965 | 1.0000 |
| 0.70 | 0.20 | 0.10 | 0.9993 | 0.9982 | 0.9965 | 1.0000 |
| 0.40 | 0.40 | 0.20 | 0.9992 | 0.9973 | 0.9947 | 1.0000 |

## 4. Limitations & Honest Interpretation

- `fraud_score` từ XGBoost chưa qua post-hoc probability calibration.
- `anomaly_score` từ GRU Autoencoder đo độ lệch chuỗi hành vi so với mẫu bình thường, **không đồng nghĩa** giao dịch là gian lận.
- `risk_score` là điểm hỗ trợ xếp hạng rủi ro cho con người kiểm tra, **không phải** xác suất gian lận hay kết luận pháp lý.
- Khi thay bằng file PaySim thật (`data/raw/paysim.csv`), cần chạy lại pipeline này để sinh artifact và bảng metric thực tế mới.
