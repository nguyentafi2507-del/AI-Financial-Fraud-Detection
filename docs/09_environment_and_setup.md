# 09 — Environment & Setup Plan

## 1. Công cụ cần chuẩn bị

- Python 3.11 (khuyến nghị để đồng bộ môi trường).
- Git.
- GitHub account/repository.
- VS Code hoặc IDE tương đương.
- JupyterLab/Notebook.
- Docker Desktop (nếu dùng Docker).
- PostgreSQL (có thể chạy qua Docker).
- Kaggle account để tải PaySim.

## 2. Tạo môi trường Python

Windows PowerShell:

```powershell
# Tạo thư mục project và đi vào thư mục
mkdir AI-Financial-Fraud-Detection
cd AI-Financial-Fraud-Detection

# Tạo virtual environment
py -3.11 -m venv .venv

# Kích hoạt
.\.venv\Scripts\Activate.ps1

# Nâng cấp pip
python -m pip install --upgrade pip
```

Nếu PowerShell chặn activation, có thể chạy trong terminal hiện tại:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Không cần thay đổi execution policy toàn máy.

## 3. Cài thư viện

Sau khi tạo `requirements.txt`, chạy:

```powershell
pip install -r requirements.txt
```

Kiểm tra:
```powershell
python --version
pip --version
python -c "import numpy, pandas, sklearn, xgboost, torch, fastapi, streamlit; print('Environment OK')"
```

## 4. Jupyter kernel

```powershell
pip install ipykernel
python -m ipykernel install --user --name fraud-detection --display-name "Python (fraud-detection)"
```

Trong Jupyter chọn kernel `Python (fraud-detection)`.

## 5. Dataset

Tải PaySim từ Kaggle và đặt file CSV vào:
`data/raw/`

Không đưa file dataset lớn lên GitHub. Xem `data/README.md`.

## 6. Environment variables

Copy `.env.example` thành `.env`, sau đó chỉnh local values. Không commit `.env`.

## 7. PostgreSQL

Có thể chạy PostgreSQL bằng Docker Compose khi đã có file compose. Cấu hình user/password/database chỉ dùng cho môi trường local demo.

## 8. Chạy ứng dụng (sau khi implementation hoàn tất)

Backend:
```powershell
uvicorn api.main:app --reload
```

Dashboard:
```powershell
streamlit run dashboard/app.py
```

Các lệnh này chỉ chạy được sau khi các module tương ứng đã được code.

## 9. Quy tắc môi trường

- Dùng `.venv` riêng cho project.
- Không cài package vào Python hệ thống nếu không cần.
- Pin phiên bản thư viện sau khi môi trường ổn định.
- Lưu `pip freeze` hoặc dùng lockfile ở giai đoạn release.
- Không chia sẻ API keys, database passwords hoặc token trong GitHub.
