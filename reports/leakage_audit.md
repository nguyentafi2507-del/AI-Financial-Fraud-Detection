# Data Leakage Audit Report (Version 1.0)

Tài liệu này kiểm toán toàn bộ các cột dữ liệu đầu vào của PaySim và các quy tắc trích xuất đặc trưng hành vi nhằm ngăn chặn data leakage trong huấn luyện, đánh giá và suy luận (inference).

## 1. Kiểm toán từng cột dữ liệu PaySim

| Cột PaySim | Thời điểm khả dụng thực tế | Trạng thái trong v1.0 | Lý do kiểm toán |
|---|---|---|---|
| `step` | Trước/tại thời điểm giao dịch | **USED** | Trục thời gian mô phỏng (giờ), dùng cho temporal split, `hour_of_day`, `time_since_last_txn` và rolling windows. |
| `type` | Tại thời điểm yêu cầu giao dịch | **USED** | Encode one-hot cố định (`CASH_IN`, `CASH_OUT`, `DEBIT`, `PAYMENT`, `TRANSFER`). |
| `amount` | Tại thời điểm yêu cầu giao dịch | **USED** | Biến đổi `log1p(amount)` và so sánh với lịch sử trước đó của tài khoản. |
| `nameOrig` | Tại thời điểm yêu cầu giao dịch | **KEY ONLY** | Khóa định danh tài khoản (`account_id`) để gom lịch sử, không đưa ID thô làm feature số. |
| `nameDest` | Tại thời điểm yêu cầu giao dịch | **DERIVED ONLY** | Chỉ tính `is_new_recipient` và `recipient_txn_count` từ lịch sử trước đó; không dùng ID thô làm feature. |
| `oldbalanceOrg` | Phụ thuộc hệ thống nguồn | **EXCLUDED (Audited)** | Loại khỏi baseline v1.0 vì nhiều nghiên cứu chỉ ra tương quan giả tạo do cơ chế mô phỏng của PaySim và không phải lúc nào cũng đồng nhất giữa training/inference. |
| `oldbalanceDest` | Thường không khả dụng với ngân hàng gửi | **EXCLUDED (Audited)** | Ngân hàng/tài khoản nguồn thường không thấy số dư tài khoản người nhận bên ngoài. |
| `newbalanceOrig` | **SAU** khi giao dịch hoàn tất | **PROHIBITED** | Post-hoc leakage nghiêm trọng; bị chặn cứng tại `PROHIBITED_INFERENCE_COLUMNS` và `clean_transactions()`. |
| `newbalanceDest` | **SAU** khi giao dịch hoàn tất | **PROHIBITED** | Post-hoc leakage nghiêm trọng; bị chặn cứng tại `PROHIBITED_INFERENCE_COLUMNS`. |
| `isFraud` | Nhãn hậu kiểm (ground truth) | **TARGET ONLY** | Không bao giờ xuất hiện trong feature matrix; API reject mọi payload gửi kèm trường lạ (`extra="forbid"`). |
| `isFlaggedFraud` | Luật hậu kiểm của simulator | **PROHIBITED** | Không dùng làm input feature; có thể đối chiếu riêng trong EDA. |

## 2. Cơ chế chống Leakage trong mã nguồn

1. **Temporal Split không chồng lấn step (`backend/src/data/preprocessing.py`)**:
   - Sắp xếp ổn định theo `(step, event_order)`.
   - Cắt biên theo giá trị `step` nguyên vẹn: `max(train.step) < min(val.step) <= max(val.step) < min(test.step)`.
   - Kiểm tra bắt buộc mỗi split có tối thiểu `min_positive_per_split` ca fraud.
2. **State Machine Past-Only (`backend/src/behavioral/feature_extractor.py`)**:
   - `AccountRollingState` luôn tính feature cho giao dịch $i$ **trước khi** cập nhật trạng thái bằng giao dịch $i$.
   - Training (batch) và API inference (single transaction) dùng chung 100% logic trạng thái, loại bỏ training-serving skew.
   - Truy vấn DB cho inference (`backend/database/repositories/account_repository.py` — `AccountRepository.get_prior_transactions_df`) lọc `step <= target.step`, loại trừ chính `transaction_id` đang xét và **không đọc cột `is_fraud_label`**.
3. **Fit Preprocessor / Thresholds đúng chuẩn**:
   - `scale_pos_weight` của XGBoost chỉ tính trên tập train.
   - `StandardScaler` của GRU Autoencoder chỉ `fit` trên các bước hợp lệ (không padding) của **chuỗi bình thường (`is_fraud == 0`) trong tập train**.
   - Decision thresholds và trọng số Risk Fusion chỉ chọn trên tập validation; tập test chỉ đánh giá sau khi chốt cấu hình.

## 3. Kiểm chứng tự động bằng Test Suite

- `tests/unit/test_data_pipeline.py`: kiểm tra drop cột leakage và thứ tự bước thời gian của temporal split.
- `tests/unit/test_behavioral_features.py`:
  - `test_strict_no_future_leakage_online_and_batch`: thay đổi/thêm giao dịch tương lai (`step > T`) cho kết quả hoàn toàn bất biến tại thời điểm `T`.
  - `test_batch_and_single_transaction_exact_parity`: kiểm tra khớp tuyệt đối giữa batch training và online inference.
  - `test_feature_schema_rejects_prohibited_columns`: đảm bảo schema từ chối ngay khi phát hiện `isFraud`, `newbalanceOrig`, ...
- `tests/integration/test_api.py`: kiểm tra API trả HTTP `422` nếu client cố tình gửi kèm `isFraud` trong JSON request.
