# Baseline Model Evaluation Report

> **Generated UTC:** 2026-12-31T07:02:43.406459+00:00  
> **Dataset Source Label:** `paysim_500k_v2`  
> **Pipeline Runtime:** 255.59s

## 1. Dataset & Temporal Split Summary

- **File:** `paysim.csv` (SHA-256 prefix: `16910f90577b0d98`)
- **Total rows:** 500,000 | **Fraud count:** 233 (0.05%)
- **Unique accounts:** 499,953 | **Unique recipients:** 214,856
- **Step range:** `1` → `20`
- **Temporal cutoffs:** `train_end_step = 17`, `val_end_step = 18` (zero step overlap between splits)

| Split | Rows | Step Range | Positive (Fraud) | Prevalence |
|---|---:|---|---:|---:|
| `train` | 391,552 | 1–17 | 204 | 0.05% |
| `val` | 49,579 | 18–18 | 16 | 0.03% |
| `test` | 58,869 | 19–20 | 13 | 0.02% |

## 2. Model Comparison on Holdout Test Split

Tất cả 4 cấu hình được đánh giá trên **cùng tập test theo thời gian**, với threshold chọn hoàn toàn trên tập validation (không điều chỉnh theo tập test).

| Detector | Threshold | Precision | Recall | F1-score | PR-AUC | ROC-AUC | TP | FP | FN | Alert Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `xgboost_only` | 0.8140 | 0.9000 | 0.6923 | 0.7826 | 0.8110 | 0.9983 | 9 | 1 | 4 | 0.02% |
| `gru_autoencoder_only` | 0.5000 | 0.2857 | 0.6154 | 0.3902 | 0.2503 | 0.9499 | 8 | 20 | 5 | 0.05% |
| `rules_only` | 0.6000 | 0.2414 | 0.5385 | 0.3333 | 0.2487 | 0.9153 | 7 | 22 | 6 | 0.05% |
| `hybrid_risk_engine` | 0.6962 | 0.8182 | 0.6923 | 0.7500 | 0.7780 | 0.9626 | 9 | 2 | 4 | 0.02% |

## 3. Model & Risk Fusion Configuration

### XGBoost Fraud Classifier
- **Schema version:** `2.0.0`
- **scale_pos_weight (train only):** `100.000`
- **Best iteration:** `31`
- **Validation-selected threshold:** `0.8140` (`validation_max_f1`)
- **Probability calibrated:** `False`

### GRU Sequence Autoencoder
- **Sequence length:** `8` | **Normal train sequences:** `391,348`
- **Reconstruction loss formula:** `0.70 * masked_continuous_mse + 0.30 * masked_categorical_mse`
- **Normalization mode:** `log10_sigmoid` (scale=`0.4138`)
- **Validation raw threshold:** `0.068569` (`validation_max_f1_on_reconstruction_error`)
- **Validation normal error stats:** median=`0.00002`, p95=`0.00013`, p99=`0.00044`

### Risk Fusion Weights (Validation Grid Search)
- **Selected weights:** `w_fraud=0.7`, `w_anomaly=0.2`, `w_rules=0.1`
- **Thresholds:** `UNUSUAL >= 0.4525`, `HIGH_RISK >= 0.6962`

| w_fraud | w_anomaly | w_rules | Val PR-AUC | Val F1 | Val Precision | Val Recall |
|---:|---:|---:|---:|---:|---:|---:|
| 0.60 | 0.25 | 0.15 | 0.7849 | 0.7778 | 0.7000 | 0.8750 |
| 0.50 | 0.30 | 0.20 | 0.7756 | 0.7778 | 0.7000 | 0.8750 |
| 0.50 | 0.20 | 0.30 | 0.7315 | 0.7179 | 0.6087 | 0.8750 |
| 0.70 | 0.20 | 0.10 | 0.8105 | 0.8000 | 0.7368 | 0.8750 |
| 0.40 | 0.40 | 0.20 | 0.7804 | 0.7879 | 0.7647 | 0.8125 |

## 4. Limitations & Honest Interpretation

- `fraud_score` từ XGBoost chưa qua post-hoc probability calibration.
- `anomaly_score` từ GRU Autoencoder đo độ lệch chuỗi hành vi so với mẫu bình thường, **không đồng nghĩa** giao dịch là gian lận.
- `risk_score` là điểm hỗ trợ xếp hạng rủi ro cho con người kiểm tra, **không phải** xác suất gian lận hay kết luận pháp lý.
- Khi thay bằng file PaySim thật (`data/raw/paysim.csv`), cần chạy lại pipeline này để sinh artifact và bảng metric thực tế mới.
