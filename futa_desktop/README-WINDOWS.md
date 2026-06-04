# FUTA Voice Studio — Windows build

> **Quan trọng**: `.exe` Windows **không thể build từ máy Mac**. PyInstaller chỉ build cho OS hiện hành, và PyTorch có wheel riêng từng nền tảng. Phải build trên máy Windows.

Repo đã sẵn 3 đường để có installer Windows — chọn theo điều kiện thực tế.

---

## 🥇 Cách 1 — GitHub Actions (khuyên dùng)

**Ưu**: Tự động, miễn phí cho repo private trong giới hạn, ra `.exe` + Inno installer trong ~15 phút. Không cần máy Windows.

**Cách làm**:

```bash
# 1. Tạo repo GitHub (private được)
cd /Users/phamhongduy/OmniVoice
git init && git add -A && git commit -m "FUTA Voice Studio v0.1.0"
gh repo create futaland/voice-studio --private --source=. --push

# 2. Push tag để trigger build
git tag v0.1.0
git push origin v0.1.0

# 3. Theo dõi build
gh run watch
```

Sau ~15 phút vào tab **Actions → build-windows → Artifacts**, tải về:
- `FUTA-Voice-Studio-Windows-installer.zip` chứa `FUTA-Voice-Studio-Setup-0.1.0.exe`
- `FUTA-Voice-Studio-Windows-portable.zip` chứa folder portable

Khi push tag `v*`, file `.exe` còn được tự attach vào GitHub Release.

**Workflow file**: `.github/workflows/build-windows.yml`

---

## 🥈 Cách 2 — Build trên Windows VM (UTM trên Mac)

Nếu không muốn dùng GitHub:

1. Cài [UTM](https://mac.getutm.app/) trên Mac (miễn phí).
2. Tải Windows 11 ARM64 ISO từ [Microsoft Insider](https://www.microsoft.com/en-us/software-download/windowsinsiderpreviewARM64). Cấp 30GB disk + 8GB RAM cho VM.
3. Trong Windows VM:
   ```powershell
   # Cài Python 3.12 + Git
   winget install Python.Python.3.12
   winget install Git.Git
   winget install JRSoftware.InnoSetup     # cho installer .exe

   # Clone repo (hoặc copy folder từ Mac share)
   git clone https://github.com/futaland/voice-studio.git
   cd voice-studio

   # Build
   powershell -ExecutionPolicy Bypass -File futa_desktop\build-windows.ps1
   ```
4. Output: `dist\FUTA-Voice-Studio-Setup-0.1.0.exe`

> ⚠️ Windows ARM64 dùng PyTorch x86_64 qua emulation **rất chậm**. Nếu cần test thực tế, mượn máy Windows AMD64 thật.

---

## 🥉 Cách 3 — Build trên Windows PC thật

Đem 1 USB mang repo qua máy Windows (10/11 x64), 1 lệnh:

```powershell
# Trong PowerShell, cd vào folder repo
powershell -ExecutionPolicy Bypass -File futa_desktop\build-windows.ps1
```

Script tự động:
1. Tạo `.venv-win\` (Python venv)
2. Cài PyTorch CPU + transformers + omnivoice + pywebview + pyinstaller
3. Chạy PyInstaller → folder portable `dist\FUTA Voice Studio\`
4. Nếu đã cài Inno Setup 6 → tạo `dist\FUTA-Voice-Studio-Setup-0.1.0.exe`

**Thời gian**: lần đầu ~15-20 phút (kéo wheel torch ~700MB). Lần sau tăng tốc nhờ cache pip.

**Flags hữu ích**:
```powershell
# Skip cài deps (venv đã có rồi, build lại nhanh)
powershell -ExecutionPolicy Bypass -File futa_desktop\build-windows.ps1 -SkipDeps

# Skip Inno Setup (chỉ cần folder portable)
powershell -ExecutionPolicy Bypass -File futa_desktop\build-windows.ps1 -SkipInno
```

---

## Pre-requisites trên máy user (sau khi cài)

| Yêu cầu | Cách kiểm tra |
|---|---|
| **Windows 10 1809+ hoặc Windows 11** | `winver` |
| **CPU x86_64** (AVX2 khuyến nghị) | `wmic cpu get name` |
| **WebView2 Runtime** | Windows 11 có sẵn; Windows 10 cài [tại đây](https://developer.microsoft.com/en-us/microsoft-edge/webview2/) |
| **8GB RAM** trở lên | Task Manager → Performance |
| **6GB ổ trống** (cho cài + model HF cache) | `dir C:\` |
| **Internet lần đầu** | Để tải model OmniVoice (~3.5GB từ HuggingFace) |

Inno installer (`FUTA-Voice-Studio-Setup-0.1.0.exe`) sẽ tự check WebView2 trước khi cho cài tiếp.

---

## Troubleshooting

### `pyinstaller: torch DLL not found` khi run .exe
Thiếu `--collect-all torch`. Spec đã có rồi — nếu vẫn lỗi: xoá `build\` và `dist\` rồi build lại.

### `WebView2 runtime not installed` khi mở app
Tải installer Evergreen [tại đây](https://go.microsoft.com/fwlink/p/?LinkId=2124703) (~2MB), chạy 1 lần là xong.

### `Antivirus chặn .exe`
PyInstaller-bundled `.exe` chưa được signed → một số antivirus (Bitdefender, Avast) báo false-positive. Hai cách:
- **Production**: mua **Code Signing Certificate EV** (~$300/năm, vd SSL.com) → sign `.exe` + installer
- **Tạm**: thêm exception trong antivirus, hoặc upload lên VirusTotal cho FUTA Land IT kiểm chứng

### `.exe` chạy nhưng app không mở cửa sổ
Mở `cmd` rồi chạy `"C:\Program Files\FUTA Voice Studio\FUTA Voice Studio.exe"` xem log. Thường do thiếu WebView2 hoặc port 8002 bị chiếm.

### Build CUDA (cho máy có GPU NVIDIA, tăng tốc 40×)
Sửa `build-windows.ps1`:
```powershell
& $venvPython -m pip install torch==2.8.0 torchaudio==2.8.0 `
    --index-url https://download.pytorch.org/whl/cu128
```
+ set env `OMNIVOICE_DEVICE=cuda:0` trước khi mở app.

---

## Distribute installer

Khi đã có `FUTA-Voice-Studio-Setup-0.1.0.exe`:

1. **SharePoint nội bộ FUTA Land** — upload lên, gửi link cho nhân viên.
2. **Intune / SCCM** — IT đẩy installer qua tool MDM cho cả công ty.
3. **Network share** — copy lên `\\futaland-server\apps\voice-studio\`.

Khuyến nghị viết hướng dẫn 1 trang kèm:
- File installer
- Yêu cầu cấu hình
- Câu hỏi thường gặp (model tải lần đầu ~5 phút, v.v.)
- Hotline IT FUTA Land
