"""FastAPI wrapper for OmniVoice — POC cho FUTA Land internal app.

Endpoints:
- GET  /health           : trạng thái + thông tin device/model
- POST /tts              : auto voice (chỉ cần text)
- POST /tts/design       : voice design qua thuộc tính (instruct)
- POST /tts/clone        : voice cloning (multipart upload ref audio)

Trả về audio/wav (24 kHz, mono, PCM 16-bit).
"""

from __future__ import annotations

import io
import logging
import os
import time
from contextlib import asynccontextmanager
from typing import Optional

import numpy as np
import soundfile as sf
import torch
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from omnivoice import OmniVoice

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("futa-omnivoice")

MODEL_ID = os.environ.get("OMNIVOICE_MODEL", "k2-fsa/OmniVoice")
DEVICE = os.environ.get("OMNIVOICE_DEVICE", "mps")  # mps | cuda:0 | cpu
DTYPE_NAME = os.environ.get("OMNIVOICE_DTYPE", "float32")  # mps: float32 an toàn nhất
SAMPLE_RATE = 24000

_dtype_map = {
    "float16": torch.float16,
    "bfloat16": torch.bfloat16,
    "float32": torch.float32,
}


class TTSRequest(BaseModel):
    text: str = Field(..., description="Văn bản cần đọc (tiếng Việt OK).")
    num_step: int = Field(32, ge=4, le=64, description="Số bước diffusion (16 nhanh, 32 chất lượng).")
    speed: float = Field(1.0, gt=0.3, lt=2.5)
    duration: Optional[float] = Field(None, description="Cố định thời lượng (giây). Ghi đè speed.")


class DesignRequest(TTSRequest):
    instruct: str = Field(..., description="Mô tả giọng, vd: 'female, warm, low pitch'.")


def _to_wav_bytes(audio: np.ndarray, sr: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, audio, sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Loading OmniVoice model=%s device=%s dtype=%s ...", MODEL_ID, DEVICE, DTYPE_NAME)
    t0 = time.time()
    dtype = _dtype_map.get(DTYPE_NAME, torch.float32)
    model = OmniVoice.from_pretrained(MODEL_ID, device_map=DEVICE, dtype=dtype)
    app.state.model = model
    app.state.loaded_at = time.time()
    log.info("Model loaded in %.1fs", time.time() - t0)
    yield
    log.info("Shutting down.")


app = FastAPI(
    title="FUTA Land — OmniVoice TTS",
    description="POC nội bộ: text-to-speech tiếng Việt + voice cloning/design qua OmniVoice.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model": MODEL_ID,
        "device": DEVICE,
        "dtype": DTYPE_NAME,
        "sample_rate": SAMPLE_RATE,
    }


def _generate(model, **kwargs) -> bytes:
    t0 = time.time()
    audio_list = model.generate(**kwargs)
    audio = audio_list[0] if isinstance(audio_list, list) else audio_list
    if not isinstance(audio, np.ndarray):
        audio = np.asarray(audio)
    elapsed = time.time() - t0
    rtf = elapsed / (len(audio) / SAMPLE_RATE) if len(audio) else float("inf")
    log.info("Generated %.2fs audio in %.2fs (RTF=%.3f)", len(audio) / SAMPLE_RATE, elapsed, rtf)
    return _to_wav_bytes(audio)


def _build_kwargs(req: TTSRequest) -> dict:
    kwargs = {"text": req.text, "num_step": req.num_step, "speed": req.speed}
    if req.duration is not None:
        kwargs["duration"] = req.duration
    return kwargs


@app.post("/tts", responses={200: {"content": {"audio/wav": {}}}})
def tts_auto(req: TTSRequest):
    try:
        wav = _generate(app.state.model, **_build_kwargs(req))
    except Exception as exc:
        log.exception("TTS auto failed")
        raise HTTPException(status_code=500, detail=str(exc))
    return Response(content=wav, media_type="audio/wav")


@app.post("/tts/design", responses={200: {"content": {"audio/wav": {}}}})
def tts_design(req: DesignRequest):
    try:
        kwargs = _build_kwargs(req)
        kwargs["instruct"] = req.instruct
        wav = _generate(app.state.model, **kwargs)
    except Exception as exc:
        log.exception("TTS design failed")
        raise HTTPException(status_code=500, detail=str(exc))
    return Response(content=wav, media_type="audio/wav")


# Định dạng đã được OmniVoice/libsndfile xử lý native — không cần transcode.
_NATIVE_AUDIO_EXTS = {".wav", ".flac", ".ogg", ".aiff", ".aif", ".mp3"}


def _ensure_ffmpeg_for_pydub() -> None:
    """Trỏ pydub tới ffmpeg bundled (imageio_ffmpeg) — quan trọng khi đóng gói .app."""
    try:
        import imageio_ffmpeg
        from pydub import AudioSegment

        ff = imageio_ffmpeg.get_ffmpeg_exe()
        AudioSegment.converter = ff
        # ffprobe đi cùng package: cùng dir, đổi tên
        probe = os.path.join(os.path.dirname(ff), "ffprobe")
        if os.path.exists(probe):
            AudioSegment.ffprobe = probe
        # Cho pydub tìm thấy qua env nếu nó dùng utils khác
        os.environ.setdefault("PYDUB_FFMPEG", ff)
    except Exception as exc:
        log.warning("Không set được ffmpeg bundled: %s — fallback sang ffmpeg trên PATH.", exc)


_ensure_ffmpeg_for_pydub()


def _normalize_to_wav(src_path: str, dst_path: str) -> None:
    """Convert mọi format ffmpeg đọc được (m4a, aac, mp4, opus, webm, wma, amr, ...)
    sang WAV mono 24 kHz. Dùng pydub (ffmpeg) — nuốt được file iPhone Voice Memo."""
    from pydub import AudioSegment

    audio = AudioSegment.from_file(src_path)  # ffmpeg autodetect
    audio = audio.set_channels(1).set_frame_rate(24000)
    audio.export(dst_path, format="wav")


@app.post("/tts/clone", responses={200: {"content": {"audio/wav": {}}}})
async def tts_clone(
    text: str = Form(...),
    ref_audio: UploadFile = File(...),
    ref_text: Optional[str] = Form(None),
    num_step: int = Form(32),
    speed: float = Form(1.0),
):
    ts = int(time.time() * 1000)
    safe_name = os.path.basename(ref_audio.filename or "ref.bin")
    raw_path = f"/tmp/futa_tts_out/_ref_{ts}_{safe_name}"
    wav_path: Optional[str] = None
    try:
        with open(raw_path, "wb") as f:
            f.write(await ref_audio.read())

        # Xác định có cần transcode không (theo extension thật).
        ext = os.path.splitext(safe_name)[1].lower()
        if ext in _NATIVE_AUDIO_EXTS:
            input_path = raw_path
        else:
            wav_path = f"/tmp/futa_tts_out/_ref_{ts}.wav"
            try:
                _normalize_to_wav(raw_path, wav_path)
            except Exception as exc:
                log.exception("Failed to transcode reference audio %s", safe_name)
                raise HTTPException(
                    status_code=415,
                    detail=f"Không decode được file '{safe_name}'. "
                           "Hỗ trợ: wav, mp3, flac, ogg, m4a, aac, mp4, opus, webm, wma, amr. "
                           f"Lỗi gốc: {exc}",
                )
            input_path = wav_path
            log.info("Transcoded %s -> WAV mono 24kHz", safe_name)

        kwargs = {
            "text": text,
            "ref_audio": input_path,
            "num_step": num_step,
            "speed": speed,
        }
        if ref_text:
            kwargs["ref_text"] = ref_text
        wav = _generate(app.state.model, **kwargs)
    except HTTPException:
        raise
    except Exception as exc:
        log.exception("TTS clone failed")
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        for p in (raw_path, wav_path):
            if p:
                try:
                    os.remove(p)
                except OSError:
                    pass
    return Response(content=wav, media_type="audio/wav")


@app.get("/")
def root():
    return JSONResponse({"name": "FUTA Land OmniVoice", "docs": "/docs"})
