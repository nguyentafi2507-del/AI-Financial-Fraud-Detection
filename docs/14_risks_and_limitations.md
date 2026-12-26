# 14 — Risks, Limitations & Responsible Use

## 1. Dataset limitations

PaySim là synthetic dataset. Hành vi được mô phỏng không đại diện toàn bộ giao dịch ngoài đời. Kết quả không thể được diễn giải là hiệu năng thực tế của ngân hàng.

## 2. Fraud label limitations

Nhãn `isFraud` phản ánh kịch bản mô phỏng. Một giao dịch có anomaly score cao không có nghĩa là fraud. Một giao dịch có fraud score thấp cũng không đảm bảo an toàn.

## 3. Data leakage

Đây là rủi ro kỹ thuật nghiêm trọng. Nếu dùng balance sau giao dịch hoặc feature tính từ toàn bộ lịch sử, metric có thể cao giả tạo. Cần temporal feature construction và leakage tests.

## 4. Class imbalance

Fraud hiếm khiến accuracy dễ gây hiểu nhầm. False positive có thể gây phiền toái; false negative có thể bỏ sót rủi ro. Cần báo cáo cả precision và recall.

## 5. Concept drift

Hành vi giao dịch thay đổi theo thời gian. MVP chưa có online drift monitoring/retraining. Có thể ghi nhận đây là hướng phát triển tiếp theo.

## 6. Privacy

- Chỉ dùng dữ liệu synthetic/public có quyền sử dụng.
- Không đưa thông tin tài khoản thật vào demo.
- Không log dữ liệu nhạy cảm.
- Không commit `.env`, credentials hoặc raw private data.

## 7. Human-in-the-loop

Hệ thống chỉ đưa ra cảnh báo và khuyến nghị. Người dùng cần xác minh qua kênh chính thức của tổ chức tài chính. Không tự động khóa tài khoản, hủy giao dịch hoặc hoàn tiền.

## 8. Communication

Cách diễn đạt phù hợp:
- “potentially suspicious transaction”
- “unusual compared with available history”
- “risk assessment”
- “requires verification”

Tránh:
- “guaranteed fraud detection”
- “100% accurate”
- “bank-grade security”
- “confirmed fraud” khi chưa có xác minh độc lập.
