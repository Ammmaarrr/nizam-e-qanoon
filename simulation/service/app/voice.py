from __future__ import annotations

import io
import os
import tempfile
import threading
import wave
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .config import Settings


class TtsRequest(BaseModel):
    characterId: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=6000)
    voice: str = Field(min_length=1, max_length=128)
    language: str = Field(default="en-PK", max_length=32)


@dataclass
class LocalVoiceService:
    settings: Settings
    _whisper: object | None = None
    _piper: dict[str, object] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def default_voice_path(self) -> Path:
        return self.settings.voice_dir / "en_US-lessac-medium.onnx"

    def ready(self) -> dict[str, object]:
        return {
            "enabled": self.settings.voice_enabled,
            "stt_model": self.settings.voice_stt_model,
            "stt_model_loaded": self._whisper is not None,
            "tts_default_voice_present": self.default_voice_path.is_file(),
            "voice_dir": str(self.settings.voice_dir),
        }

    def transcribe(self, audio: bytes) -> str:
        if not audio:
            raise ValueError("empty audio")
        model = self._get_whisper()
        path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temporary:
                temporary.write(audio)
                path = Path(temporary.name)
            segments, _ = model.transcribe(
                str(path), language=self.settings.voice_stt_language, beam_size=1, best_of=1, vad_filter=True
            )
            return " ".join(segment.text.strip() for segment in segments).strip()
        finally:
            if path is not None:
                path.unlink(missing_ok=True)

    def synthesize(self, request: TtsRequest) -> bytes:
        voice = self._get_piper(request.voice)
        chunks = list(voice.synthesize(request.text))
        if not chunks:
            raise ValueError("no speech audio generated")
        output = io.BytesIO()
        with wave.open(output, "wb") as wav:
            first = chunks[0]
            wav.setframerate(first.sample_rate)
            wav.setsampwidth(first.sample_width)
            wav.setnchannels(first.sample_channels)
            for chunk in chunks:
                wav.writeframes(chunk.audio_int16_bytes)
        return output.getvalue()

    def _get_whisper(self):
        with self._lock:
            if self._whisper is None:
                from faster_whisper import WhisperModel

                # ponytail: CPU INT8 is the deliberate laptop ceiling; upgrade by setting a CUDA model only after measurement.
                self._whisper = WhisperModel(self.settings.voice_stt_model, device="cpu", compute_type="int8", cpu_threads=4)
            return self._whisper

    def _get_piper(self, requested_voice: str):
        with self._lock:
            voice_name = requested_voice if requested_voice.endswith(".onnx") else f"{requested_voice}.onnx"
            path = self.settings.voice_dir / voice_name
            if not path.is_file():
                path = self.default_voice_path
            if not path.is_file():
                raise FileNotFoundError(f"Piper voice model is missing: {path}")
            key = str(path)
            if key not in self._piper:
                from piper import PiperVoice

                self._piper[key] = PiperVoice.load(str(path))
            return self._piper[key]


def create_voice_router(service: LocalVoiceService) -> APIRouter:
    router = APIRouter(prefix="/voice", tags=["voice"])

    @router.get("/ready")
    async def ready() -> dict[str, object]:
        return service.ready()

    @router.post("/stt")
    async def stt(request: Request) -> dict[str, str]:
        if not service.settings.voice_enabled:
            raise HTTPException(503, "Local voice is disabled")
        if request.headers.get("content-type", "").split(";", 1)[0] != "audio/wav":
            raise HTTPException(415, "Expected audio/wav")
        audio = await request.body()
        if len(audio) > service.settings.voice_max_audio_bytes:
            raise HTTPException(413, "Audio exceeds local voice limit")
        try:
            text = await run_in_threadpool(service.transcribe, audio)
        except ValueError as exc:
            raise HTTPException(422, "No speech was received") from exc
        except Exception as exc:
            raise HTTPException(503, "Speech recognition is unavailable") from exc
        return {"text": text}

    @router.post("/tts", response_class=Response)
    async def tts(request: TtsRequest) -> Response:
        if not service.settings.voice_enabled:
            raise HTTPException(503, "Local voice is disabled")
        try:
            audio = await run_in_threadpool(service.synthesize, request)
        except FileNotFoundError as exc:
            raise HTTPException(503, "Text-to-speech voice model is unavailable") from exc
        except Exception as exc:
            raise HTTPException(503, "Text-to-speech is unavailable") from exc
        return Response(content=audio, media_type="audio/wav")

    return router
