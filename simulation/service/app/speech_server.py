"""The courtroom's recogniser on a GPU (D-431): python speech_server.py --model <name or folder> --port 8091

One file that needs nothing else of this repository, so a Kaggle or a rented machine can be given it alone. It takes a WAV
or an Ogg Opus recording and returns {text, language, seconds}. It keeps nothing: no recording and no transcript is written or logged. With
NQ_SPEECH_TOKEN_SHA256 set, a request must carry the token whose digest that is. With --voice it also passes the court's live
voice's requests on to a llama.cpp server beside it (D-454): text in, the sound's codes out, and nothing kept either.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import secrets
import threading
import time
import urllib.request
import wave

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

# The weights are held in 8 bits and the sums done in 16 (owner, D-442): half the card, the same reading. Needs a card of compute
# capability 7.0 or later (T4, L4, L40S, A10, A100).
COMPUTE_TYPE = "int8_float16"
URDU_AS_HEARD = ("ur", "hi", "pa", "sd")
# The words of this court, which steer a recogniser between two spellings of the same sounds ("PW-1", "Qanun-e-Shahadat").
COURT_WORDS = {
    "en": "My Lord, objection: leading, hearsay, speculation, irrelevant. Section 161, section 342, Qanun-e-Shahadat, FIR, CCTV, PW-1, the accused, "
          "Ahmed Khan, Bilal Hussain, Sana Tariq, call data, recovery memo, identification parade.",
    "ur": "جناب والا، اعتراض ہے۔ ملزم، گواہ، دفعہ 161، دفعہ 342، قانون شہادت، شناخت پریڈ، برآمدگی، شک کا فائدہ، بریت، احمد خان، بلال حسین، ثنا طارق، ایف آئی آر، سی سی ٹی وی",
}


# The most the model may write for one window of thirty seconds. Its limit, 448, counts the hint as well (113 for the Urdu one),
# and it refuses the recording when the two together could pass it. Urdu runs to about eight a second, so 300 is never short.
MOST_TOKENS = 300


def heard_language(probabilities: dict[str, float]) -> str:
    urdu = sum(probabilities.get(name, 0.0) for name in URDU_AS_HEARD)
    return "ur" if urdu >= probabilities.get("en", 0.0) else "en"


def read_wav(audio: bytes, rate: int = 16000):
    """16-bit PCM at the recogniser's own rate, which is how the client records it; another rate is brought to it."""
    import numpy as np
    try:
        with wave.open(io.BytesIO(audio)) as wav:
            channels, width, source, frames = wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.readframes(wav.getnframes())
    except (wave.Error, EOFError) as exc:
        raise ValueError("not a WAV recording") from exc
    if width != 2:
        raise ValueError("expected 16-bit PCM")
    samples = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples[: samples.size // channels * channels].reshape(-1, channels).mean(axis=1)
    if source != rate and samples.size:
        wanted = int(samples.size * rate / source)
        samples = np.interp(np.arange(wanted) * source / rate, np.arange(samples.size), samples).astype(np.float32)
    return samples


def read_audio(audio: bytes):
    """A recording as the client packs it for the journey (Ogg Opus), or a WAV."""
    if audio.startswith(b"RIFF"):
        return read_wav(audio)
    import av
    import numpy as np
    try:   # read here, not by faster-whisper's own opener, whose call to PyAV changed between versions
        with av.open(io.BytesIO(audio)) as container:
            resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
            pieces = [out.to_ndarray().ravel() for frame in container.decode(audio=0) for out in resampler.resample(frame)]
            pieces += [out.to_ndarray().ravel() for out in resampler.resample(None)]
        return np.concatenate(pieces).astype(np.float32)
    except Exception as exc:  # noqa: BLE001 - whatever the decoder objects to, the sender is told it cannot be read
        raise ValueError("the recording cannot be opened") from exc


def _suspect(text: str, hint: str) -> bool:
    """Whether a reading recites the court's words back (what a recogniser does with noise) or has fallen into a loop."""
    words, told = re.findall(r"\w+", text.lower()), re.findall(r"\w+", hint.lower())
    runs = {tuple(told[i:i + 5]) for i in range(len(told) - 4)}
    if any(tuple(words[i:i + 5]) in runs for i in range(len(words) - 4)):
        return True
    threes = [tuple(words[i:i + 3]) for i in range(len(words) - 2)]
    return any(threes.count(one) >= 4 for one in set(threes))


def _one_encoding(model) -> None:
    """Hearing which language it is and reading the words need the same encoding of the sound, the longest step: made once."""
    if getattr(model, "_nq_once", False):
        return
    import numpy as np
    plain, kept = model.encode, [None, None]

    def encode(features):
        if kept[0] is None or kept[0].shape != features.shape or not np.array_equal(kept[0], features):
            kept[0], kept[1] = np.array(features), plain(features)
        return kept[1]
    model.encode, model._nq_once = encode, True


def read_words(model, samples, language: str = "auto", court_words: bool = True, beam: int = 1) -> tuple[str, str]:
    """(what was said, en or ur). '' when there is no speech in the recording: a knock or a fan is never made into words."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    if not get_speech_timestamps(samples, VadOptions(min_speech_duration_ms=120)):
        return "", language if language in ("en", "ur") else "en"
    _one_encoding(model)
    if language not in ("en", "ur"):
        features = model.feature_extractor(samples)[..., :-1]   # as transcribe() trims it, so the encoding is the same one
        language = heard_language(dict(model.detect_language(features=features)[2]))
    hint = COURT_WORDS[language] if court_words else None
    text = ""
    for prompt in dict.fromkeys((hint, None)):
        segments, _ = model.transcribe(samples, language=language, beam_size=beam, best_of=1, temperature=0, vad_filter=False,
                                       condition_on_previous_text=False, initial_prompt=prompt, max_new_tokens=min(MOST_TOKENS, 60 + int(len(samples) / 16000 * 25)))
        text = " ".join(segment.text.strip() for segment in segments).strip()
        if not prompt or not _suspect(text, prompt):
            break
    return text, language


# What the live voice may ask of its model. Nothing else is passed on, and never more codes than a minute and a bit of speech.
VOICE_ASKS, MOST_CODES = ("prompt", "n_predict", "temperature", "top_p", "top_k", "min_p", "samplers", "seed"), 1800


def write_codes(address: str, asked: dict) -> list[int]:
    body = {key: asked[key] for key in VOICE_ASKS if key in asked}
    body.update(n_predict=min(MOST_CODES, max(1, int(body.get("n_predict", MOST_CODES)))), return_tokens=True, cache_prompt=False, stream=False)
    request = urllib.request.Request(f"{address}/completion", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        return json.load(reply)["tokens"]


def create_app(model, court_words: bool = True, token_sha256: str = "", beam: int = 1, voice: str = ""):
    app, busy = FastAPI(title="nq-speech"), threading.Lock()

    @app.middleware("http")
    async def bearer(request: Request, call_next):
        if token_sha256:
            digest = hashlib.sha256(request.headers.get("authorization", "").removeprefix("Bearer ").encode()).hexdigest()
            if not secrets.compare_digest(digest, token_sha256):
                return JSONResponse({"detail": "a bearer token is required"}, 401)
        return await call_next(request)

    def transcribe(samples, language: str, partial: bool) -> dict:
        started = time.perf_counter()
        if not busy.acquire(blocking=not partial):
            return {"text": "", "language": language if language != "auto" else "en", "busy": True, "seconds": 0.0}
        try:
            text, language = read_words(model, samples, language, court_words, 1 if partial else beam)
        finally:
            busy.release()
        return {"text": text, "language": language, "seconds": round(time.perf_counter() - started, 3)}

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "voice": bool(voice)}

    @app.post("/completion")
    async def speak(request: Request):
        if not voice:
            return JSONResponse({"detail": "no voice here"}, 404)
        try:
            asked = json.loads(await request.body())
            if not isinstance(asked.get("prompt"), str) or not 0 < len(asked["prompt"]) <= 4000:
                raise ValueError
        except (ValueError, AttributeError):
            return JSONResponse({"detail": "a prompt is required"}, 422)
        try:
            return {"tokens": await run_in_threadpool(write_codes, voice, asked)}
        except (OSError, KeyError, ValueError):
            return JSONResponse({"detail": "the voice did not answer"}, 502)

    @app.post("/transcribe")
    async def route(request: Request, language: str = "auto", partial: bool = False):
        body = await request.body()
        if len(body) > 10 * 1024 * 1024:
            return JSONResponse({"detail": "the recording is too long"}, 413)
        try:
            samples = read_audio(body)
        except ValueError as exc:
            return JSONResponse({"detail": str(exc)}, 422)
        if samples.size < 1600:
            return {"text": "", "language": "en", "seconds": 0.0}
        return await run_in_threadpool(transcribe, samples, language, partial)

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--port", type=int, default=8091)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--device-index", type=int, default=0)
    parser.add_argument("--compute-type", default=COMPUTE_TYPE)
    parser.add_argument("--beam", type=int, default=1)
    parser.add_argument("--no-court-words", action="store_true")
    parser.add_argument("--voice", default="", help="the address of the live voice's llama.cpp server, if one runs here")
    args = parser.parse_args()
    import numpy as np
    import uvicorn
    from faster_whisper import WhisperModel
    model = WhisperModel(args.model, device=args.device, device_index=args.device_index, compute_type=args.compute_type)
    list(model.transcribe(np.zeros(16000, dtype=np.float32), language="en")[0])   # the first call sets up the card
    uvicorn.run(create_app(model, not args.no_court_words, os.getenv("NQ_SPEECH_TOKEN_SHA256", ""), args.beam, args.voice), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
