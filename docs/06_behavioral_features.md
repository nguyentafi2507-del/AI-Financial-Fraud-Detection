# 06 — Behavioral Feature Design

## 1. Nguyên tắc

Mọi feature phải được tính từ dữ liệu có sẵn trước thời điểm giao dịch đang đánh giá. Với giao dịch tại thời điểm T, không được sử dụng giao dịch sau T.

Mỗi feature cần ghi:
- tên.
- ý nghĩa.
- công thức.
- cửa sổ thời gian.
- nguồn dữ liệu.
- thời điểm khả dụng.
- cách xử lý khi thiếu lịch sử.

## 2. Transaction-level features

| Feature | Ý nghĩa |
|---|---|
| `amount_log` | Log-transform amount để giảm lệch |
| `transaction_type` | Loại giao dịch đã encode |
| `hour_of_day` | Giờ trong ngày nếu chuyển step thành giờ |
| `time_since_last_txn` | Thời gian từ giao dịch trước |
| `is_new_recipient` | Recipient chưa xuất hiện trong lịch sử trước đó |

## 3. Account-level rolling features

| Feature | Cửa sổ | Ý nghĩa |
|---|---|---|
| `txn_count_1h` | 1 giờ | Số giao dịch trước đó trong 1 giờ |
| `txn_count_24h` | 24 giờ | Tần suất giao dịch |
| `total_amount_24h` | 24 giờ | Tổng amount lịch sử |
| `avg_amount_7d` | 7 ngày | Amount trung bình |
| `std_amount_7d` | 7 ngày | Độ biến động amount |
| `max_amount_7d` | 7 ngày | Amount lớn nhất |
| `unique_recipients_24h` | 24 giờ | Số người nhận khác nhau |
| `recipient_txn_count` | lịch sử | Số lần từng recipient xuất hiện |
| `amount_deviation` | baseline | Mức lệch amount so với profile |

PaySim step là giờ mô phỏng; quy đổi cửa sổ phải nhất quán.

## 4. Baseline account profile

Một profile cơ bản có thể lưu:
- total transaction count.
- average amount.
- standard deviation.
- median amount.
- maximum amount.
- transaction type distribution.
- unique recipients.
- average time gap.
- last observed step.

Không nên chỉ dựa vào mean/std nếu amount phân phối lệch mạnh. Có thể dùng median, quantiles và log amount.

## 5. Cold-start accounts

Khi account chưa có lịch sử:
- đặt `history_count = 0`.
- đặt `insufficient_history = true`.
- không tự gán anomaly score thấp chỉ vì không có dữ liệu.
- dùng transaction-level features và rules có thể áp dụng.
- giải thích rằng đánh giá hành vi bị hạn chế do thiếu lịch sử.

## 6. Tránh leakage

Ví dụ sai:
- tính average amount của account trên toàn bộ dataset rồi dùng để đánh giá giao dịch ở quá khứ.
- tính recipient count có chứa giao dịch đang xét hoặc giao dịch tương lai nếu feature được định nghĩa là lịch sử trước giao dịch.
- dùng `newbalanceOrig` để dự đoán trước khi giao dịch diễn ra.

Ví dụ đúng:
- sắp xếp theo step.
- tại mỗi transaction, truy vấn/tính rolling stats từ các transaction trước đó.
- cập nhật profile sau khi đánh giá theo quy ước mô phỏng.

## 7. Kiểm thử features

Các test case tối thiểu:
1. Account mới không có lịch sử.
2. Account có một giao dịch lịch sử.
3. Recipient mới.
4. Recipient cũ.
5. Hai giao dịch cùng step.
6. Lịch sử rỗng.
7. Amount bằng 0 hoặc giá trị không hợp lệ.
8. Transaction ở đầu dataset.
9. Transaction tại ranh giới rolling window.
10. Đảm bảo không dùng transaction tương lai.

## 8. Feature schema

Lưu thứ tự feature trong một artifact/versioned config. Training và inference phải sử dụng cùng:
- tên feature.
- thứ tự.
- dtype.
- encoding.
- normalization.
- missing value handling.
