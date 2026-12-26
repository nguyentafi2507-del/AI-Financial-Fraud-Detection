# 00 — Project Overview

## 1. Tên dự án

**AI-Powered Financial Fraud Detection & Behavioral Anomaly Analysis**

## 2. Ý tưởng

Một tài khoản có thể có hành vi tài chính tương đối ổn định: thường giao dịch loại nào, số tiền khoảng bao nhiêu, tần suất ra sao, thường chuyển đến những người nhận nào và thường hoạt động vào thời điểm nào.

Hệ thống xây dựng một hồ sơ hành vi từ lịch sử giao dịch. Khi có giao dịch mới, hệ thống xem xét đồng thời:
- Giao dịch có giống các mẫu gian lận đã được gán nhãn không?
- Giao dịch có bất thường so với lịch sử của chính tài khoản không?
- Có vi phạm các quy tắc phát hiện đáng ngờ đã định nghĩa không?

Kết quả là một đánh giá rủi ro kèm các tín hiệu giải thích và gợi ý xử lý.

## 3. Người dùng mục tiêu của bản demo

- Người dùng giả lập muốn kiểm tra một giao dịch.
- Nhà phân tích muốn xem lý do giao dịch bị đánh dấu.
- Người xem demo muốn hiểu cách ML, Deep Learning và rule engine phối hợp.

## 4. Luồng sử dụng chính

1. Nạp dữ liệu lịch sử của tài khoản.
2. Làm sạch và sắp xếp dữ liệu theo thời gian.
3. Tạo behavioral profile và các đặc trưng lịch sử.
4. Người dùng gửi một giao dịch mới.
5. Feature extractor tạo đặc trưng tại thời điểm đánh giá.
6. XGBoost trả về fraud score.
7. GRU Autoencoder trả về anomaly score.
8. Rule engine sinh các tín hiệu/rule flags.
9. Risk engine tổng hợp các tín hiệu.
10. Recommendation engine tạo cảnh báo, lý do và hướng dẫn.
11. API lưu kết quả và dashboard hiển thị.

## 5. Kết quả đầu ra

Một kết quả đánh giá tối thiểu gồm:
- transaction identifier
- account identifier (dữ liệu giả lập)
- fraud score
- anomaly score
- rule signals
- risk score
- risk level
- reasons
- recommended actions
- model/version metadata
- timestamp đánh giá

## 6. Nguyên tắc thiết kế

- Chỉ dùng thông tin đã có trước thời điểm giao dịch đang đánh giá.
- Không để dữ liệu tương lai lọt vào behavioral features.
- Phân biệt anomaly với fraud.
- Đánh giá trên dữ liệu mất cân bằng bằng PR-AUC, precision, recall và F1.
- Lưu được lý do cảnh báo để kết quả có thể giải thích.
- Tách notebook nghiên cứu khỏi module inference có thể gọi từ API.
- Không đưa thông tin nhạy cảm thật vào dataset demo.
