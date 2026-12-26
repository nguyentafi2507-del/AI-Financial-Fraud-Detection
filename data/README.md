# Data Directory

## Expected layout

```text
data/
├── raw/
│   └── paysim.csv
└── processed/
```

## Download

1. Mở https://www.kaggle.com/datasets/ealaxi/paysim1
2. Đăng nhập Kaggle.
3. Tải dataset theo điều khoản hiện hành.
4. Giải nén file CSV.
5. Đặt file vào `data/raw/`.
6. Kiểm tra tên file thực tế và cập nhật config nếu cần.

## Git policy

- Không commit raw dataset dung lượng lớn.
- Không commit dữ liệu riêng tư.
- Không commit file tạm, cache hoặc derived dataset lớn.
- README và scripts cần mô tả cách tái tạo dữ liệu.

## Data integrity

Ghi lại:
- nguồn tải.
- ngày tải.
- tên file.
- kích thước.
- số dòng/cột.
- checksum nếu cần reproducibility.
- phiên bản preprocessing.

Không chỉnh sửa raw file trực tiếp; tạo processed outputs riêng.
