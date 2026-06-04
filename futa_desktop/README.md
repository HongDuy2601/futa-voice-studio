# FUTA Voice Studio (desktop POC)

Native desktop app cho OmniVoice TTS — UI HTML/CSS/JS bọc bằng `pywebview` (WKWebView trên macOS, WebView2 trên Windows). Backend Python (FastAPI sidecar) tự khởi chạy khi mở app.

```
futa_desktop/
├── app.py              # Launcher: spawn sidecar + open native window
├── run.sh              # Dev launch shortcut
└── ui/
    ├── index.html      # Single window UI
    ├── style.css
    └── app.js          # Calls FastAPI at http://127.0.0.1:8002
```

## Chạy dev mode

```bash
cd /Users/phamhongduy/OmniVoice
./futa_desktop/run.sh
# hoặc:
.venv/bin/python futa_desktop/app.py
```

Cửa sổ "FUTA Voice Studio" mở ngay; góc trên phải hiển thị trạng thái sidecar (vàng=đang load, xanh=ready).

### Env vars

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `OMNIVOICE_DEVICE` | `mps` | `mps` / `cuda:0` / `cpu` |
| `FUTA_PORT` | `8002` | Port FastAPI sidecar |
| `FUTA_DEBUG` | `0` | Set `1` để bật devtools |

## Đóng gói thành `.app` / `.dmg` (production)

### Cách 1: `py2app` (đơn giản nhất cho Mac)

```bash
.venv/bin/python -m pip install py2app
# Tạo setup.py rồi:
.venv/bin/python setup.py py2app
# Output: dist/FUTA Voice Studio.app
```

Cấu hình `setup.py` mẫu (tạo ở repo root):

```python
from setuptools import setup
APP = ["futa_desktop/app.py"]
DATA_FILES = [("ui", ["futa_desktop/ui/index.html",
                       "futa_desktop/ui/style.css",
                       "futa_desktop/ui/app.js"])]
OPTIONS = {
    "iconfile": "futa_desktop/assets/futa.icns",
    "plist": {"CFBundleName": "FUTA Voice Studio",
              "CFBundleIdentifier": "vn.futaland.voice"},
    "packages": ["omnivoice", "torch", "transformers", "soundfile",
                 "webview", "fastapi", "uvicorn"],
    "includes": ["futa_api.main"],
    "excludes": ["tkinter", "test", "tests"],
}
setup(app=APP, data_files=DATA_FILES, options={"py2app": OPTIONS},
      setup_requires=["py2app"])
```

> **Lưu ý**: Bundle sẽ rất to (~4–5 GB) vì kéo cả PyTorch. Có thể skip model file, để app tự download lần đầu chạy → bundle giảm còn ~2 GB.

### Cách 2: PyInstaller (xuất 1 file `.exe` cho Windows)

```bash
.venv/bin/python -m pip install pyinstaller
.venv/bin/pyinstaller --windowed --name "FUTA Voice Studio" \
  --add-data "futa_desktop/ui:ui" \
  --hidden-import futa_api.main \
  futa_desktop/app.py
```

### Cách 3: Tauri (cho cross-platform installer cao cấp)

UI HTML/CSS/JS này đã viết theo chuẩn — copy thẳng vào `src-tauri/dist/`, dùng Tauri sidecar feature để launch Python backend. Lúc đó installer chỉ ~30MB shell + Python embedded.

## Roadmap tiếp theo

- [ ] Persist history ra `~/Library/Application Support/FUTA Voice Studio/`
- [ ] Voice library: quản lý nhiều giọng đã clone (lưu reference audio + tên)
- [ ] Batch mode: paste danh sách dòng → render 1 lúc
- [ ] Auto-update qua Sparkle (Mac) / WinSparkle (Win)
- [ ] Code signing + notarization (cần Apple Developer ID + Windows EV cert)
- [ ] Internal update server FUTA Land
- [ ] Watermark audio output (truy vết file rò rỉ)
- [ ] RBAC: ai được dùng voice clone, audit log

## Stack hiện tại

- **UI**: HTML5 + CSS3 + Vanilla JS (~7KB tổng) — không framework, dễ port sang Tauri/Electron
- **Shell**: pywebview 6.x + WKWebView (Cocoa)
- **API**: FastAPI + uvicorn (sidecar process)
- **Engine**: OmniVoice (k2-fsa) — Apache-2.0
