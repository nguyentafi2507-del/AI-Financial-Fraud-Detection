# 02 — Dataset Research: PaySim

## 1. Dataset được chọn

**PaySim Synthetic Financial Dataset for Fraud Detection**

Nguồn tải: https://www.kaggle.com/datasets/ealaxi/paysim1

PaySim là dữ liệu giao dịch tài chính di động được mô phỏng. Dữ liệu phù hợp để xây dựng prototype phát hiện gian lận theo giao dịch và thử nghiệm phân tích hành vi tài khoản.

## 2. Các cột quan trọng

| Cột | Mô tả | Dự kiến sử dụng |
|---|---|---|
| `step` | Bước thời gian mô phỏng; mỗi step tương ứng một giờ | Sắp xếp thời gian, time gap |
| `type` | Loại giao dịch | Encode category |
| `amount` | Số tiền giao dịch | Feature |
| `nameOrig` | Tài khoản gửi | Account key |
| `nameDest` | Tài khoản nhận | Recipient novelty/history |
| `oldbalanceOrg` | Số dư người gửi trước giao dịch | Chỉ dùng sau khi kiểm tra leakage |
| `newbalanceOrig` | Số dư người gửi sau giao dịch | Không dùng mặc định cho inference trước giao dịch |
| `oldbalanceDest` | Số dư người nhận trước giao dịch | Cần đánh giá khả năng có sẵn tại thời điểm inference |
| `newbalanceDest` | Số dư người nhận sau giao dịch | Không dùng mặc định cho inference trước giao dịch |
| `isFraud` | Nhãn fraud | Target |
| `isFlaggedFraud` | Cờ phát hiện theo logic mô phỏng | Không dùng làm feature mặc định; có thể là baseline/analysis |

## 3. Cảnh báo data leakage

Một số trường số dư trước/sau giao dịch có thể phản ánh kết quả xử lý giao dịch trong mô phỏng. Đặc biệt, các trường `newbalance...` không tồn tại trước khi giao dịch được thực hiện trong một kịch bản inference thực tế.

Quy tắc an toàn:
1. Không đưa `isFraud` vào feature.
2. Không đưa `isFlaggedFraud` vào feature mặc định.
3. Không dùng các trường số dư sau giao dịch làm feature cho dự đoán trước giao dịch.
4. Đánh giá kỹ `oldbalanceOrg` và `oldbalanceDest`; chỉ sử dụng nếu mô tả được nguồn dữ liệu và thời điểm khả dụng.
5. Ưu tiên features tính từ lịch sử giao dịch trước giao dịch hiện tại.
6. Tạo temporal split, không shuffle ngẫu nhiên toàn bộ dữ liệu rồi mới chia train/test.

## 4. Đặc điểm mất cân bằng

Fraud thường chiếm tỷ lệ rất nhỏ so với giao dịch bình thường. Vì vậy:
- Accuracy không phải metric chính.
- Dùng Precision, Recall, F1 và PR-AUC.
- Luôn báo cáo fraud prevalence trong từng split.
- Kiểm tra confusion matrix và false positive/false negative.
- Không chỉ tối ưu recall mà bỏ qua số lượng cảnh báo sai.

## 5. Kế hoạch EDA

Notebook `01_eda.ipynb` cần trả lời:
- Dataset có bao nhiêu dòng/cột?
- Kiểu dữ liệu và missing values?
- Tỷ lệ fraud?
- Phân bố transaction type?
- Phân bố amount theo nhãn?
- Fraud phân bố theo step ra sao?
- Tài khoản gửi/nhận có bao nhiêu giá trị duy nhất?
- Các trường nào có nguy cơ leakage?
- Có trùng lặp hoặc giá trị không hợp lệ không?

Notebook `02_behavioral_analysis.ipynb`:
- Số giao dịch theo tài khoản.
- Phân bố amount theo tài khoản.
- Khoảng thời gian giữa giao dịch.
- Số recipient duy nhất.
- Hành vi theo loại giao dịch.
- So sánh profile của một số tài khoản bình thường và tài khoản có giao dịch fraud.

## 6. Temporal split

Ví dụ chiến lược:
- Train: các step đầu.
- Validation: các step kế tiếp.
- Test: các step cuối.

Tỷ lệ cụ thể phải xác định sau khi xem phân bố fraud theo thời gian. Không chia cứng nếu một split không có đủ fraud cases.

Khi tạo features cho validation/test, chỉ sử dụng giao dịch xảy ra trước hoặc tại thời điểm hợp lệ theo quy ước inference. Không dùng dữ liệu tương lai.

## 7. Giới hạn dataset

- Đây là dữ liệu synthetic, không phản ánh đầy đủ dữ liệu ngân hàng thực.
- Không đại diện cho mọi loại lừa đảo, phishing hoặc social engineering.
- Mẫu fraud được mô phỏng theo một số kịch bản nhất định.
- Kết quả tốt trên PaySim không chứng minh hiệu quả trên dữ liệu production.
- Tài khoản và giao dịch là dữ liệu giả lập; không dùng để suy luận danh tính thật.

## 8. Deliverables

- Dataset không commit lên GitHub nếu dung lượng lớn hoặc điều khoản không cho phép.
- `data/README.md` mô tả cách tải và đặt file.
- EDA notebook.
- Báo cáo leakage audit.
- Tài liệu temporal split và feature availability.
