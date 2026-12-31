# Data Leakage Audit Report (Version 2.0)

Tài liệu này kiểm toán toàn bộ các cột dữ liệu đầu vào của PaySim và các quy tắc trích xuất đặc trưng hành vi (`v2.0.0`, 37 tabular features + `8×13` sequence features) nhằm ngăn chặn data leakage trong huấn luyện, đánh giá và suy luận (inference).

## 1. Kiểm toán từng cột dữ liệu PaySim

| Cột PaySim | Thời điểm khả dụng thực tế | Trạng thái trong v2.0 | Lý do kiểm toán |
|---|---|---|---|
| `step` | Trước/tại thời điểm giao dịch | **USED** | Trục thời gian mô phỏng (giờ), dùng cho temporal split, `hour_of_day`, `time_since_last_txn` và rolling windows. |
| `type` | Tại thời điểm yêu cầu giao dịch | **USED** | Encode one-hot cố định (`CASH_IN`, `CASH_OUT`, `DEBIT`, `PAYMENT`, `TRANSFER`). |
| `amount` | Tại thời điểm yêu cầu giao dịch | **USED** | Biến đổi `log1p(amount)`, kiểm tra `is_round_amount`, so sánh với lịch sử trước đó và số dư trước giao dịch. |
| `nameOrig` | Tại thời điểm yêu cầu giao dịch | **KEY ONLY** | Khóa định danh tài khoản gửi (`account_id`) để gom lịch sử quá khứ (`AccountRollingState`), không đưa ID thô làm feature số. |
| `nameDest` | Tại thời điểm yêu cầu giao dịch | **DERIVED ONLY (Past-Only)** | Dùng làm khóa định danh `RecipientRollingState` (chỉ tính giao dịch quá khứ: `dest_txn_count_1h/24h`, `dest_total_amount_24h_log`, `dest_unique_senders_24h`, `dest_history_count_log`, `dest_amount_ratio_24h`) và cờ tiền tố `dest_is_merchant` (`M...`). Không dùng ID thô làm feature. |
| `oldbalanceOrg` | **TRƯỚC** khi giao dịch diễn ra (ngân hàng gửi luôn biết số dư hiện có của chủ tài khoản) | **USED (Audited Pre-Transaction)** | Đổi tên thành `old_balance_org` trong `clean_transactions()` và tùy chọn (`optional`) ở API inference (`has_balance_info`). Tạo `old_balance_org_log`, `amount_to_balance_ratio`, `balance_after_estimate_log` (tính thuần từ `max(old_balance_org - amount, 0)`), `is_emptying_account`, `amount_exceeds_balance`. *Lưu ý minh bạch:* trong bộ giả lập PaySim, kịch bản gian lận thường rút cạn số dư nên đặc trưng này tăng mạnh benchmark trên PaySim; ở môi trường thực tế cần theo dõi phân phối định kỳ. |
| `oldbalanceDest` | Thường **KHÔNG** khả dụng với ngân hàng gửi | **EXCLUDED (Audited)** | Ngân hàng/tài khoản nguồn thường không thấy số dư tài khoản người nhận bên ngoài; tiếp tục loại bỏ tại `AUDITED_EXCLUDED_BALANCE_COLUMNS`. |
| `newbalanceOrig` | **SAU** khi giao dịch hoàn tất | **PROHIBITED** | Post-hoc leakage nghiêm trọng; bị chặn cứng tại `PROHIBITED_INFERENCE_COLUMNS` và `clean_transactions()`. |
| `newbalanceDest` | **SAU** khi giao dịch hoàn tất | **PROHIBITED** | Post-hoc leakage nghiêm trọng; bị chặn cứng tại `PROHIBITED_INFERENCE_COLUMNS`. |
| `isFraud` | Nhãn hậu kiểm (ground truth) | **TARGET ONLY** | Không bao giờ xuất hiện trong feature matrix; API reject mọi payload gửi kèm trường lạ (`extra="forbid"`). |
| `isFlaggedFraud` | Luật hậu kiểm của simulator | **PROHIBITED** | Không dùng làm input feature; bị chặn cứng tại `PROHIBITED_INFERENCE_COLUMNS`. |

## 2. Cơ chế chống Leakage trong mã nguồn

1. **Temporal Split không chồng lấn step (`backend/src/data/preprocessing.py`)**:
   - Sắp xếp ổn định theo `(step, event_order)`.
   - Cắt biên theo giá trị `step` nguyên vẹn: `max(train.step) < min(val.step) <= max(val.step) < min(test.step)`.
   - Kiểm tra bắt buộc mỗi split có tối thiểu `min_positive_per_split` ca fraud.
2. **Dual State Machine Past-Only (`backend/src/behavioral/feature_extractor.py`)**:
   - Cả `AccountRollingState` (người gửi) và `RecipientRollingState` (người nhận) đều tính đặc trưng cho giao dịch $i$ **trước khi** gọi `update()` để nạp giao dịch $i$ vào trạng thái quá khứ.
   - Training (batch) và API inference (single transaction) dùng chung 100% logic trạng thái, loại bỏ training-serving skew.
   - Truy vấn DB cho inference (`AccountRepository.get_prior_context_transactions_df`) chỉ đọc các giao dịch có `step <= target.step` (loại trừ `target.transaction_id`) của cả `account_id` và `recipient_id`, tuyệt đối **không đọc cột `is_fraud_label`**.
3. **Fit Preprocessor / Thresholds đúng chuẩn**:
   - `scale_pos_weight` (có giới hạn trần `max_scale_pos_weight`) của XGBoost chỉ tính trên tập train; early stopping theo dõi `aucpr` trên tập validation.
   - `StandardScaler` của GRU Autoencoder chỉ `fit` trên các bước hợp lệ (không padding) của **chuỗi bình thường (`is_fraud == 0`) trong tập train**.
   - Decision thresholds, `log10_sigmoid` scale của GRU và trọng số Risk Fusion chỉ chọn trên tập validation; tập test chỉ đánh giá sau khi chốt cấu hình.

## 3. Kiểm chứng tự động bằng Test Suite

- `tests/unit/test_data_pipeline.py`: kiểm tra drop cột leakage (`isFraud`, `isFlaggedFraud`, `newbalanceOrig`, `newbalanceDest`, `oldbalanceDest`) và thứ tự bước thời gian của temporal split.
- `tests/unit/test_behavioral_features.py`:
  - `test_strict_no_future_leakage_online_and_batch`: thay đổi/thêm giao dịch tương lai (`step > T`) cho kết quả hoàn toàn bất biến tại thời điểm `T` (kiểm tra cả đặc trưng người gửi và người nhận).
  - `test_batch_and_single_transaction_exact_parity`: kiểm tra khớp tuyệt đối giữa batch training và online inference cho cả 37 tabular features và `8×13` sequences.
  - `test_feature_schema_rejects_prohibited_columns`: đảm bảo schema từ chối ngay khi phát hiện `isFraud`, `newbalanceOrig`, `newbalanceDest`, `isFlaggedFraud`.
- `tests/integration/test_api.py`: kiểm tra API trả HTTP `422` nếu client cố tình gửi kèm `isFraud` trong JSON request.
