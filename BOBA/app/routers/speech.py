"""Authenticated loopback speech. Audio is never written to disk."""

import io
import re
import threading
import wave
from functools import lru_cache
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from .auth import current

router = APIRouter(prefix="/voice", dependencies=[Depends(current)])
VOICE = Path(__file__).resolve().parents[2] / "voice_models" / "en_US-amy-medium.onnx"
lock = threading.Lock()
RATE = 16000
MAX_BYTES = RATE * 2 * 45


@lru_cache(maxsize=1)
def engines():
    try:
        from faster_whisper import WhisperModel
        from piper import PiperVoice

        return (
            WhisperModel(
                "base",
                device="cpu",
                compute_type="int8",
                cpu_threads=4,
                local_files_only=True,
            ),
            PiperVoice.load(str(VOICE)),
        )
    except Exception as exc:
        raise HTTPException(
            503, "Voice models unavailable. Run Setup Voice.cmd and restart BOBA."
        ) from exc


@router.post("/ready")
def ready():
    with lock:
        engines()
    return {"ready": True}


def recognize(raw):
    with lock:
        model, _ = engines()
        import numpy as np

        audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
        if np.max(np.abs(audio)) < 0.006:
            return ""
        segments, _ = model.transcribe(
            audio,
            language="en",
            beam_size=1,
            temperature=0,
            condition_on_previous_text=False,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 450, "speech_pad_ms": 200},
        )
        return " ".join(
            s.text.strip() for s in segments if s.no_speech_prob < 0.65
        ).strip()


@router.post("/transcribe")
async def transcribe(request: Request):
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(415, "Expected 16 kHz mono PCM.")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Speech exceeds 45 seconds.")
        raw.extend(chunk)
    if len(raw) < 3200 or len(raw) % 2:
        raise HTTPException(422, "Invalid audio length.")
    return {"text": await run_in_threadpool(recognize, raw)}


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


def synthesize(text):
    text = re.sub(r"```[\s\S]*?```", " See the chat for the code. ", text)
    text = re.sub(r"https?://\S+", "the link in chat", text)
    text = re.sub(r"[*#_`]+", "", text).strip()
    if not text:
        raise HTTPException(422, "No text to speak.")
    buffer = io.BytesIO()
    with lock:
        _, speaker = engines()
        with wave.open(buffer, "wb") as wav:
            speaker.synthesize_wav(text, wav)
    return buffer.getvalue()


@router.post("/speak")
def speak(data: Speech):
    return Response(
        synthesize(data.text),
        media_type="audio/wav",
        headers={"Cache-Control": "no-store"},
    )
