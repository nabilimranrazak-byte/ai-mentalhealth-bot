"""Authenticated loopback speech. Audio is never written to disk."""

import io
from typing import Literal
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
def recognition_engine():
    try:
        from faster_whisper import WhisperModel

        return WhisperModel(
            "base",
            device="cpu",
            compute_type="int8",
            cpu_threads=4,
            local_files_only=True,
        )
    except Exception as exc:
        raise HTTPException(
            503, "Voice models unavailable. Run Setup Voice.cmd and restart BOBA."
        ) from exc


class VoiceChoice(BaseModel):
    voice: Literal["af_heart", "af_bella", "am_michael", "amy"] = "af_heart"
    speed: float = Field(default=1.0, ge=0.85, le=1.15)


@lru_cache(maxsize=2)
def speaker_engine(engine):
    try:
        if engine == "amy":
            from piper import PiperVoice

            return PiperVoice.load(str(VOICE))
        from kokoro_onnx import Kokoro
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        session = ort.InferenceSession(
            str(VOICE.parent / "kokoro-v1.0.onnx"),
            options,
            providers=["CPUExecutionProvider"],
        )
        return Kokoro.from_session(session, str(VOICE.parent / "voices-v1.0.bin"))
    except Exception as exc:
        raise HTTPException(
            503,
            "Voice unavailable. Choose another voice or run Setup Voice.cmd and restart.",
        ) from exc


@router.post("/ready")
def ready(data: VoiceChoice = VoiceChoice()):
    with lock:
        recognition_engine()
        speaker_engine("amy" if data.voice == "amy" else "kokoro")
    return {"ready": True}


def recognize(raw):
    with lock:
        model = recognition_engine()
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


class Speech(VoiceChoice):
    text: str = Field(min_length=1, max_length=4000)


def synthesize(text, voice="af_heart", speed=1.0):
    text = re.sub(r"```[\s\S]*?```", " See the chat for the code. ", text)
    text = re.sub(r"https?://\S+", "the link in chat", text)
    text = re.sub(r"[*#_`]+", "", text).strip()
    if not text:
        raise HTTPException(422, "No text to speak.")
    buffer = io.BytesIO()
    with lock:
        with wave.open(buffer, "wb") as wav:
            if voice == "amy":
                speaker_engine("amy").synthesize_wav(text, wav)
            else:
                import numpy as np

                speaker = speaker_engine("kokoro")
                samples, rate = speaker.create(
                    text, voice=voice, speed=speed, lang="en-us"
                )
                wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                wav.writeframes(
                    (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
                )
    return buffer.getvalue()


@router.post("/speak")
def speak(data: Speech):
    return Response(
        synthesize(data.text, data.voice, data.speed),
        media_type="audio/wav",
        headers={"Cache-Control": "no-store"},
    )
