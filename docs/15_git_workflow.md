# 15 — Git & GitHub Workflow

## 1. Khởi tạo

```powershell
git init
git add .
git commit -m "docs: add project planning package"
git branch -M main
git remote add origin <YOUR_REPOSITORY_URL>
git push -u origin main
```

Thay `<YOUR_REPOSITORY_URL>` bằng URL repository của bạn.

## 2. Branch convention

- `main`: phiên bản ổn định.
- `feat/data-pipeline`
- `feat/behavioral-features`
- `feat/xgboost-model`
- `feat/gru-autoencoder`
- `feat/risk-engine`
- `feat/api`
- `feat/dashboard`
- `test/integration`
- `docs/readme`

## 3. Commit convention

- `feat:` tính năng mới.
- `fix:` sửa lỗi.
- `docs:` tài liệu.
- `test:` kiểm thử.
- `refactor:` tái cấu trúc.
- `chore:` cấu hình/công cụ.

Ví dụ:
```powershell
git add backend/src/behavioral
git commit -m "feat: add account behavioral feature extraction"
```

## 4. Quy tắc Git

- Không commit `.env`.
- Không commit `.venv/`, `frontend/node_modules/`, `frontend/dist/`.
- Không commit dataset lớn (`data/raw/*`, `data/processed/*`, `Dataset/`) hoặc tài liệu PDF tham khảo (`Paper/`).
- Không commit cache, logs hoặc notebook checkpoints.
- Không commit model artifacts lớn nếu chưa cân nhắc Git LFS hoặc release assets.
- Không push code chưa chạy test cơ bản (`.\.venv\Scripts\pytest.exe` và `npm --prefix frontend run build`).

## 5. Pull request checklist

- [ ] Mục tiêu thay đổi rõ.
- [ ] Không có secrets.
- [ ] Tests phù hợp đã chạy.
- [ ] Docs được cập nhật.
- [ ] Không làm thay đổi feature schema ngoài dự kiến.
- [ ] Không thêm leakage.
