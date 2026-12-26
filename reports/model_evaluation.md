# Baseline Model Evaluation Report

> **Generated UTC:** 2026-12-26T07:52:36.716456+00:00  
> **Dataset Source Label:** `synthetic_smoke_paysim_schema`  
> **Pipeline Runtime:** 5.03s

> [!IMPORTANT]
> Kết quả dưới đây được đo trên **dữ liệu synthetic smoke chuẩn schema PaySim** (`scripts/generate_synthetic_paysim.py`) nhằm kiểm chứng toàn bộ pipeline end-to-end khi chưa có file `data/raw/paysim.csv` thật từ Kaggle. **Không** dùng các chỉ số này để báo cáo như kết quả thực nghiệm trên tập PaySim gốc.

## 1. Dataset & Temporal Split Summary

- **File:** `synthetic_paysim_smoke.csv` (SHA-256 prefix: `6909fcefafba2491`)
- **Total rows:** 5,166 | **Fraud count:** 174 (3.37%)
- **Unique accounts:** 160 | **Unique recipients:** 808
- **Step range:** `1` → `360`
- **Temporal cutoffs:** `train_end_step = 254`, `val_end_step = 308` (zero step overlap between splits)

| Split | Rows | Step Range | Positive (Fraud) | Prevalence |
|---|---:|---|---:|---:|
| `train` | 3,626 | 1–254 | 119 | 3.28% |
| `val` | 779 | 255–308 | 30 | 3.85% |
| `test` | 761 | 309–360 | 25 | 3.29% |

## 2. Model Comparison on Holdout Test Split

Tất cả 4 cấu hình được đánh giá trên **cùng tập test theo thời gian**, với threshold chọn hoàn toàn trên tập validation (không điều chỉnh theo tập test).

| Detector | Threshold | Precision | Recall | F1-score | PR-AUC | ROC-AUC | TP | FP | FN | Alert Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `xgboost_only` | 0.4270 | 0.9615 | 1.0000 | 0.9804 | 1.0000 | 1.0000 | 25 | 1 | 0 | 3.42% |
| `gru_autoencoder_only` | 0.5000 | 0.1770 | 0.8000 | 0.2899 | 0.2942 | 0.8847 | 20 | 93 | 5 | 14.85% |
| `rules_only` | 0.6000 | 0.8800 | 0.8800 | 0.8800 | 0.9241 | 0.9923 | 22 | 3 | 3 | 3.29% |
| `hybrid_risk_engine` | 0.4285 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 25 | 0 | 0 | 3.29% |

## 3. Model & Risk Fusion Configuration

### XGBoost Fraud Classifier
- **Schema version:** `1.0.0`
- **scale_pos_weight (train only):** `29.471`
- **Validation-selected threshold:** `0.4270` (`validation_max_f1`)
- **Probability calibrated:** `False`

### GRU Sequence Autoencoder
- **Sequence length:** `8` | **Normal train sequences:** `3,507`
- **Reconstruction loss formula:** `0.70 * masked_continuous_mse + 0.30 * masked_categorical_mse`
- **Validation raw threshold:** `0.712430` (`validation_max_f1_on_reconstruction_error`)
- **Validation normal error stats:** median=`0.46127`, p95=`0.93117`, p99=`1.10795`

### Risk Fusion Weights (Validation Grid Search)
- **Selected weights:** `w_fraud=0.5`, `w_anomaly=0.2`, `w_rules=0.3`
- **Thresholds:** `UNUSUAL >= 0.2786`, `HIGH_RISK >= 0.4285`

| w_fraud | w_anomaly | w_rules | Val PR-AUC | Val F1 | Val Precision | Val Recall |
|---:|---:|---:|---:|---:|---:|---:|
| 0.60 | 0.25 | 0.15 | 0.9569 | 0.9492 | 0.9655 | 0.9333 |
| 0.50 | 0.30 | 0.20 | 0.9557 | 0.9492 | 0.9655 | 0.9333 |
| 0.50 | 0.20 | 0.30 | 0.9684 | 0.9492 | 0.9655 | 0.9333 |
| 0.70 | 0.20 | 0.10 | 0.9554 | 0.9492 | 0.9655 | 0.9333 |
| 0.40 | 0.40 | 0.20 | 0.9389 | 0.9310 | 0.9643 | 0.9000 |

## 4. Limitations & Honest Interpretation

- `fraud_score` từ XGBoost chưa qua post-hoc probability calibration.
- `anomaly_score` từ GRU Autoencoder đo độ lệch chuỗi hành vi so với mẫu bình thường, **không đồng nghĩa** giao dịch là gian lận.
- `risk_score` là điểm hỗ trợ xếp hạng rủi ro cho con người kiểm tra, **không phải** xác suất gian lận hay kết luận pháp lý.
- Khi thay bằng file PaySim thật (`data/raw/paysim.csv`), cần chạy lại pipeline này để sinh artifact và bảng metric thực tế mới.
