# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for FUTA Voice Studio — cross-OS (macOS arm64 + Windows x86_64).

Build commands:
    macOS:   .venv/bin/pyinstaller --noconfirm futa_desktop/futa_voice_studio.spec
    Windows: .venv\\Scripts\\pyinstaller --noconfirm futa_desktop\\futa_voice_studio.spec

Outputs:
    macOS:   dist/FUTA Voice Studio.app
    Windows: dist/FUTA Voice Studio/FUTA Voice Studio.exe
"""
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform.startswith("win")

REPO = Path(SPECPATH).resolve().parent  # type: ignore[name-defined]

# ---- Data files ----
datas = [
    (str(REPO / "futa_desktop" / "ui" / "index.html"), "ui"),
    (str(REPO / "futa_desktop" / "ui" / "style.css"), "ui"),
    (str(REPO / "futa_desktop" / "ui" / "app.js"), "ui"),
    (str(REPO / "futa_desktop" / "ui" / "assets" / "futaland-white.png"), "ui/assets"),
    (str(REPO / "futa_desktop" / "ui" / "assets" / "futaland-color.png"), "ui/assets"),
    (str(REPO / "futa_desktop" / "ui" / "assets" / "futaland-square.png"), "ui/assets"),
]

# Icon per-OS
if IS_MAC:
    ICON_PATH = str(REPO / "futa_desktop" / "ui" / "assets" / "futa_voice_studio.icns")
    TARGET_ARCH = "arm64"
elif IS_WIN:
    ICON_PATH = str(REPO / "futa_desktop" / "ui" / "assets" / "futa_voice_studio.ico")
    TARGET_ARCH = None  # PyInstaller pick the native arch on Windows
else:
    ICON_PATH = None
    TARGET_ARCH = None

binaries = []
hiddenimports = []

# ---- Heavy packages: collect everything ----
heavy_pkgs = [
    "torch",
    "torchaudio",
    "transformers",
    "omnivoice",
    "soundfile",
    "librosa",
    "numba",
    "webview",
    "pydub",
    "imageio_ffmpeg",
    "accelerate",
    "tokenizers",
    "huggingface_hub",
    "safetensors",
]
for pkg in heavy_pkgs:
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception as exc:
        print(f"[spec] WARN collect_all({pkg}): {exc}")

# Sidecar modules + uvicorn dynamic protocols
hiddenimports += [
    "futa_api",
    "futa_api.main",
    "uvicorn",
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
]
hiddenimports += collect_submodules("uvicorn")
hiddenimports += collect_submodules("fastapi")

# Windows-specific pywebview backend (Edge WebView2)
if IS_WIN:
    hiddenimports += [
        "webview.platforms.edgechromium",
        "webview.platforms.winforms",
        "clr_loader",
        "pythonnet",
    ]

block_cipher = None

a = Analysis(
    [str(REPO / "futa_desktop" / "app.py")],
    pathex=[str(REPO)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "PyQt5",
        "PyQt6",
        "PySide2",
        "PySide6",
        "matplotlib",
        "IPython",
        "notebook",
        "pytest",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FUTA Voice Studio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,           # --windowed
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=TARGET_ARCH,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON_PATH,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="FUTA Voice Studio",
)

# macOS: bọc thành .app bundle
if IS_MAC:
    app = BUNDLE(
        coll,
        name="FUTA Voice Studio.app",
        icon=ICON_PATH,
        bundle_identifier="vn.futaland.voice",
        version="0.1.0",
        info_plist={
            "CFBundleName": "FUTA Voice Studio",
            "CFBundleDisplayName": "FUTA Voice Studio",
            "CFBundleShortVersionString": "0.1.0",
            "CFBundleVersion": "0.1.0",
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "12.0",
            "NSHumanReadableCopyright": "© 2026 FUTA Land. Powered by OmniVoice (Apache-2.0).",
            "NSMicrophoneUsageDescription": "FUTA Voice Studio cần micro để thu giọng mẫu.",
        },
    )
# Windows: COLLECT đã tạo folder dist/FUTA Voice Studio/ chứa FUTA Voice Studio.exe + deps
# Inno Setup sẽ đóng folder này thành installer.
