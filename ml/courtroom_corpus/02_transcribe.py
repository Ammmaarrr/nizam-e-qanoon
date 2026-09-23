"""Transcribe downloaded hearing audio with faster-whisper.

Court audio here is routinely English/Urdu code-switched, and a hearing can
open with Arabic Quran recitation before switching to Urdu/English speech.
faster-whisper only detects language ONCE, from roughly the first 30 seconds,
then force-decodes the entire rest of the file as that one language -- so a
recitation at the very start would get the whole file locked onto whichever
language that opening window is classified as, garbling everything decoded
under the wrong language's token set (an Arabic recitation "translated" as
if it were Urdu comes out as nonsense words, not Arabic and not real Urdu).

To fix this, the file is processed in independent WINDOW_SECONDS chunks via
`clip_timestamps`, each with `language=None` so faster-whisper re-detects
language fresh for every chunk instead of once for the whole file. Segment
timestamps stay absolute (relative to the original file), since that's what
`clip_timestamps` is for -- restricting decode to a range without losing the
file's real timeline.

Usage:
    python 02_transcribe.py

Reads every ``raw/*.m4a`` and writes ``transcripts/<video_id>.json``:
    {"video_id": ..., "segments": [{"start": 0.0, "end": 4.2, "text": "...", "language": "ar"}, ...]}

Set HF_HOME / whisper cache to a drive with space before running if the
default (user profile) is nearly full -- e.g.:
    set HF_HOME=D:\\fyp\\.cache\\huggingface

If a model directory exists under models/faster-whisper-<MODEL_SIZE>/ (see
README -- Hugging Face's hub download path for these models has been
unreliable on this network), that local copy is used instead of triggering
a fresh hub download.
"""
import json
import pathlib
import socket

_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_only(*args, **kwargs):
    return [r for r in _orig_getaddrinfo(*args, **kwargs) if r[0] == socket.AF_INET]
socket.getaddrinfo = _ipv4_only

from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio

HERE = pathlib.Path(__file__).parent
RAW_DIR = HERE / "raw"
OUT_DIR = HERE / "transcripts"

MODEL_SIZE = "small"
LOCAL_MODEL_DIR = HERE / "models" / f"faster-whisper-{MODEL_SIZE}"
WINDOW_SECONDS = 20
SAMPLE_RATE = 16000


CHECKPOINT_EVERY_WINDOWS = 5  # balance crash-safety against I/O overhead


def transcribe_windowed(model: WhisperModel, audio_path: str, checkpoint_path: pathlib.Path) -> list[dict]:
    audio = decode_audio(audio_path, sampling_rate=SAMPLE_RATE)
    duration = len(audio) / SAMPLE_RATE

    all_segments: list[dict] = []
    window_start = 0.0
    if checkpoint_path.exists():
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        all_segments = checkpoint["segments"]
        window_start = checkpoint["next_window_start"]
        print(f"  Resuming from checkpoint at {window_start:.0f}s ({len(all_segments)} segments already done)")

    windows_since_checkpoint = 0
    while window_start < duration:
        window_end = min(window_start + WINDOW_SECONDS, duration)
        segments, info = model.transcribe(
            audio,
            language=None,
            vad_filter=True,
            clip_timestamps=[window_start, window_end],
        )
        for segment in segments:
            text = segment.text.strip()
            if not text:
                continue
            all_segments.append({
                "start": segment.start,
                "end": segment.end,
                "text": text,
                "language": info.language,
            })
        window_start = window_end
        windows_since_checkpoint += 1

        if windows_since_checkpoint >= CHECKPOINT_EVERY_WINDOWS:
            checkpoint_path.write_text(
                json.dumps({"next_window_start": window_start, "segments": all_segments}, ensure_ascii=False),
                encoding="utf-8",
            )
            windows_since_checkpoint = 0

    return all_segments


def transcribe_all() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    model_path = str(LOCAL_MODEL_DIR) if LOCAL_MODEL_DIR.exists() else MODEL_SIZE
    # Tried forcing cpu_threads=8 expecting better core utilization (default/auto only
    # used ~2.7 of 8 cores) -- measured WORSE utilization (~0.84 cores) instead, likely
    # thread-sync overhead dominating on these short 20s windowed calls. Reverted to auto.
    # GPU (Quadro M1200, Maxwell/CC 5.0) NOT usable here: ctranslate2's prebuilt CUDA 12
    # wheels dropped CC 5.0 kernel support (cudaErrorInvalidDevice at runtime); confirmed
    # via OpenNMT/CTranslate2#1765, an open upstream issue -- would require building
    # ctranslate2 from source (MSVC + CUDA toolkit) to fix, not worth it here.
    model = WhisperModel(model_path, device="cpu", compute_type="int8")

    audio_files = sorted(RAW_DIR.glob("*.m4a"))
    if not audio_files:
        print(f"No audio found in {RAW_DIR}. Run 01_download_audio.py first.")
        return

    for audio_path in audio_files:
        video_id = audio_path.stem
        out_path = OUT_DIR / f"{video_id}.json"
        checkpoint_path = OUT_DIR / f"{video_id}.partial.json"
        if out_path.exists():
            print(f"Skipping {video_id} (already transcribed)")
            continue

        print(f"Transcribing {video_id} ({WINDOW_SECONDS}s windows, per-window language detection, "
              f"checkpointing every {CHECKPOINT_EVERY_WINDOWS} windows) ...")
        segments = transcribe_windowed(model, str(audio_path), checkpoint_path)
        languages_used = sorted(set(s["language"] for s in segments))
        result = {
            "video_id": video_id,
            "detected_languages": languages_used,
            "segments": segments,
        }
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        checkpoint_path.unlink(missing_ok=True)
        print(f"Wrote {out_path} (languages seen: {', '.join(languages_used)})")


if __name__ == "__main__":
    transcribe_all()
