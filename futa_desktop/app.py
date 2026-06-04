"""FUTA Voice Studio — pywebview desktop launcher.

Hoạt động:
1. Khởi chạy FastAPI sidecar (futa_api.main:app trên 127.0.0.1:8002).
   - Dev mode: spawn `python -m uvicorn` subprocess.
   - Frozen mode (PyInstaller .app): chạy uvicorn trong THREAD nội bộ
     (cùng process) để Gatekeeper không chặn double-exec.
2. Đợi /health phản hồi.
3. Mở cửa sổ native (WKWebView) trỏ vào UI HTML đã bundle.

Run dev:
    .venv/bin/python futa_desktop/app.py
"""

from __future__ import annotations

import atexit
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import webview

# -------- Frozen / Dev detection --------
IS_FROZEN = getattr(sys, "frozen", False)

if IS_FROZEN:
    # PyInstaller --windowed: data unpacked vào sys._MEIPASS, exec ở Contents/MacOS
    BUNDLE_DIR = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    UI_DIR = BUNDLE_DIR / "ui"
    # Bundle bao gồm cả ffmpeg/bin/
    FFMPEG_DIR = BUNDLE_DIR / "ffmpeg" / "bin"
    if FFMPEG_DIR.is_dir():
        os.environ["PATH"] = f"{FFMPEG_DIR}{os.pathsep}{os.environ.get('PATH','')}"
        # pydub đọc env này
        os.environ.setdefault("PYDUB_FFMPEG", str(FFMPEG_DIR / "ffmpeg"))
        os.environ.setdefault("PYDUB_FFPROBE", str(FFMPEG_DIR / "ffprobe"))
else:
    HERE = Path(__file__).resolve().parent
    REPO = HERE.parent
    UI_DIR = HERE / "ui"
    PYTHON = REPO / ".venv" / "bin" / "python"

UI_INDEX = UI_DIR / "index.html"

# -------- Sidecar config --------
SIDECAR_HOST = "127.0.0.1"
SIDECAR_PORT = int(os.environ.get("FUTA_PORT", "8002"))
SIDECAR_HEALTH = f"http://{SIDECAR_HOST}:{SIDECAR_PORT}/health"
SIDECAR_BOOT_TIMEOUT_S = 360  # cold model download + load: ~6 min worst case
DEVICE = os.environ.get("OMNIVOICE_DEVICE", "mps")


def _is_port_alive(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        try:
            s.connect((host, port))
            return True
        except OSError:
            return False


def _wait_for_health(timeout_s: int) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(SIDECAR_HEALTH, timeout=1.5) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(1.0)
    return False


# -------- Sidecar manager --------
class Sidecar:
    def __init__(self):
        self.proc: subprocess.Popen | None = None
        self.thread: threading.Thread | None = None
        self.adopted_existing = False

    def start(self):
        if _is_port_alive(SIDECAR_HOST, SIDECAR_PORT):
            print(f"[sidecar] Port {SIDECAR_PORT} đang dùng — adopt instance hiện tại.")
            self.adopted_existing = True
            return

        os.environ.setdefault("OMNIVOICE_DEVICE", DEVICE)

        if IS_FROZEN:
            # In frozen mode chạy uvicorn TRONG cùng process bằng thread
            # → không cần spawn python subprocess (Gatekeeper / sandbox-friendly).
            print("[sidecar] Frozen mode: starting uvicorn in-process thread.")
            self.thread = threading.Thread(target=self._run_in_process, daemon=True)
            self.thread.start()
        else:
            cmd = [
                str(PYTHON), "-m", "uvicorn",
                "futa_api.main:app",
                "--host", SIDECAR_HOST,
                "--port", str(SIDECAR_PORT),
                "--log-level", "info",
            ]
            print(f"[sidecar] Dev mode subprocess: {' '.join(cmd)}")
            self.proc = subprocess.Popen(
                cmd, cwd=str(REPO),
                env={**os.environ, "PYTHONUNBUFFERED": "1"},
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1,
            )
            threading.Thread(target=self._pump_logs, daemon=True).start()

    def _run_in_process(self):
        # Import muộn — chỉ load uvicorn khi frozen mode thực sự chạy
        import uvicorn
        from futa_api.main import app as fastapi_app

        config = uvicorn.Config(
            fastapi_app,
            host=SIDECAR_HOST,
            port=SIDECAR_PORT,
            log_level="info",
        )
        server = uvicorn.Server(config)
        try:
            server.run()
        except Exception as exc:
            print(f"[sidecar] In-process uvicorn crashed: {exc}")

    def _pump_logs(self):
        if not self.proc or not self.proc.stdout:
            return
        for line in self.proc.stdout:
            sys.stdout.write(f"[sidecar] {line}")

    def stop(self):
        if self.adopted_existing:
            return
        if self.proc and self.proc.poll() is None:
            print("[sidecar] Dừng subprocess…")
            try:
                self.proc.send_signal(signal.SIGTERM)
                self.proc.wait(timeout=5)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
        # Thread daemon=True sẽ tự chết khi process exit


sidecar = Sidecar()


def _bootstrap():
    sidecar.start()
    ok = _wait_for_health(SIDECAR_BOOT_TIMEOUT_S)
    if not ok:
        print(f"[boot] WARNING: sidecar /health không phản hồi sau {SIDECAR_BOOT_TIMEOUT_S}s")
    else:
        print("[boot] Sidecar sẵn sàng.")


def main():
    atexit.register(sidecar.stop)

    threading.Thread(target=_bootstrap, daemon=True).start()

    if not UI_INDEX.exists():
        print(f"[ui] ERROR: {UI_INDEX} not found")
        sys.exit(1)

    print(f"[ui] Loading {UI_INDEX}")
    webview.create_window(
        title="FUTA Voice Studio",
        url=str(UI_INDEX),
        width=1120,
        height=760,
        min_size=(900, 600),
        background_color="#0f1419",
        text_select=True,
    )
    webview.start(debug=os.environ.get("FUTA_DEBUG") == "1")


if __name__ == "__main__":
    main()
