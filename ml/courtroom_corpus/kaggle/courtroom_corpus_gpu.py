"""Kaggle GPU version of 02_transcribe.py + 03_diarize.py (same output files), for the @SCPProceedings playlist.

Runs as a Kaggle script kernel (GPU T4 x2, internet on) with the private dataset `nq-courtroom-models` attached
(the cached pyannote models, so no Hugging Face token is needed in the cloud). Videos are processed ONE AT A TIME:
download audio (yt-dlp) -> transcribe with faster-whisper large-v3 on both GPUs (the video's 20 s windows shared
between them, language detected afresh per window as in 02_transcribe.py but limited to English/Urdu/Arabic, because
hearings switch between Arabic recitation, Urdu and English and Whisper otherwise drifts to Bengali/Hindi) while
diarizing on GPU 1 (pyannote speaker-diarization-3.1, as 03_diarize.py) -> write
/kaggle/working/transcripts/<id>.json and /kaggle/working/diarization/<id>.json -> delete the audio.
A run stops starting new videos before Kaggle's 12-hour limit; ml/courtroom_corpus/kaggle/run_batches.py sends the
next batch. BATCH is filled in by run_batches.py.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

BATCH: list[str] = []  # replaced by run_batches.py
WHISPER_MODEL = "large-v3"
WINDOW_SECONDS = 20
SAMPLE_RATE = 16000
TIME_BUDGET = 10.5 * 3600  # Kaggle stops a session at 12 h; never start a video after this
STARTED = time.time()
WORK = Path("/kaggle/working"); AUDIO = Path("/tmp/audio")
for folder in (WORK / "transcripts", WORK / "diarization", AUDIO): folder.mkdir(parents=True, exist_ok=True)
STATUS = WORK / "status.jsonl"


def log(**event):
    event["t"] = round(time.time() - STARTED, 1)
    print(json.dumps(event), flush=True)
    with STATUS.open("a", encoding="utf-8") as handle: handle.write(json.dumps(event) + "\n")


# ---- setup ----------------------------------------------------------------------------------------------------------------
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "faster-whisper>=1.1.0", "yt-dlp[default]", "pyannote.audio>=4.0.7"], check=True)
models = next(Path("/kaggle/input").rglob("models--pyannote--segmentation-3.0")).parent
shutil.copytree(models, "/tmp/hf/hub", dirs_exist_ok=True)  # writable copy: the hub library writes lock files
os.environ["HF_HOME"] = "/tmp/hf"

import huggingface_hub  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
from faster_whisper import WhisperModel  # noqa: E402
from pyannote.audio import Pipeline  # noqa: E402

gpus = torch.cuda.device_count()
log(event="setup", gpus=gpus, names=[torch.cuda.get_device_name(i) for i in range(gpus)], torch=torch.__version__)
# One Whisper per GPU: each video's windows are shared between them (the hearing is still processed one video at a time).
whispers = [WhisperModel(WHISPER_MODEL, device="cuda", device_index=i, compute_type="float16") for i in range(max(gpus, 1))]  # public: online
# pyannote's models are gated; they come only from the bundled cache, so no Hugging Face token is ever needed here.
huggingface_hub.constants.HF_HUB_OFFLINE = True; os.environ["HF_HUB_OFFLINE"] = "1"
diarizer = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1")
diarizer.to(torch.device(f"cuda:{1 if gpus > 1 else 0}"))
log(event="models_loaded", whisper=WHISPER_MODEL)


def download(video_id: str) -> Path:
    # YouTube blocks Kaggle's servers ("confirm you're not a bot"), so run_batches.py downloads on the laptop and uploads
    # 16 kHz mono Opus copies as the private dataset nq-courtroom-audio; YouTube is only the fallback.
    uploaded = next(Path("/kaggle/input").rglob(f"{video_id}.opus"), None)
    if uploaded: return uploaded
    url = f"https://www.youtube.com/watch?v={video_id}"
    base = ["yt-dlp", "-q", "--no-warnings", "-f", "bestaudio/best", "-o", str(AUDIO / f"{video_id}.%(ext)s"), url]
    result = subprocess.run(base, capture_output=True, text=True)
    if result.returncode != 0 and not shutil.which("deno"):
        # Newer YouTube pages need a JavaScript runtime for yt-dlp; install Deno once and retry.
        subprocess.run("curl -fsSL https://deno.land/install.sh | sh -s -- -y", shell=True, capture_output=True)
        os.environ["PATH"] = f"{Path.home() / '.deno' / 'bin'}:{os.environ['PATH']}"
        result = subprocess.run(base, capture_output=True, text=True)
    files = list(AUDIO.glob(f"{video_id}.*"))
    if result.returncode != 0 or not files: raise RuntimeError(f"download failed: {result.stderr.strip()[-400:]}")
    return files[0]


def decode(path: Path) -> np.ndarray:
    """16 kHz mono float32 via the ffmpeg CLI (faster_whisper.decode_audio breaks on the newest PyAV: `metadata_errors`)."""
    result = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "f32le", "-"],
                            capture_output=True)
    if result.returncode != 0: raise RuntimeError(f"ffmpeg: {result.stderr.decode(errors='replace')[-300:]}")
    return np.frombuffer(result.stdout, dtype=np.float32).copy()


LANGUAGES = ("en", "ur", "ar")  # these hearings: English, Urdu, Arabic recitation; Whisper otherwise drifts to bn/hi/fa


def window_language(model: WhisperModel, clip: np.ndarray) -> str:
    """The most likely of LANGUAGES for this window (detected afresh per window, as in 02_transcribe.py)."""
    try:
        _, _, probabilities = model.detect_language(clip)
        scores = dict(probabilities)
        return max(LANGUAGES, key=lambda code: scores.get(code, 0.0))
    except Exception:
        return "ur"


def transcribe_windows(model: WhisperModel, audio: np.ndarray, windows: list[tuple[float, float]], out: list) -> None:
    for start, end in windows:
        clip = audio[int(start * SAMPLE_RATE):int(end * SAMPLE_RATE)]
        language = window_language(model, clip)
        # Only the window goes to Whisper. Passing the whole hearing with clip_timestamps made it prepare the full
        # recording for every 20 s window: RAM swung 8-21 GB on a 3-hour hearing and a batch was killed for memory.
        found, _ = model.transcribe(clip, language=language, vad_filter=True)
        for segment in found:
            text = segment.text.strip()
            if text: out.append({"start": round(start + segment.start, 3), "end": round(start + segment.end, 3), "text": text, "language": language})


def transcribe(audio: np.ndarray, video_id: str) -> dict:
    duration = len(audio) / SAMPLE_RATE
    windows = [(start, min(start + WINDOW_SECONDS, duration)) for start in np.arange(0.0, duration, WINDOW_SECONDS)]
    parts: list[list] = [[] for _ in whispers]
    threads = [threading.Thread(target=transcribe_windows, args=(model, audio, windows[i::len(whispers)], parts[i])) for i, model in enumerate(whispers)]
    for thread in threads: thread.start()
    for thread in threads: thread.join()
    segments = sorted((segment for part in parts for segment in part), key=lambda s: s["start"])
    return {"video_id": video_id, "detected_languages": sorted({s["language"] for s in segments}), "segments": segments,
            "model": f"faster-whisper-{WHISPER_MODEL} (Kaggle GPU, languages limited to {'/'.join(LANGUAGES)})"}


def diarize(audio: np.ndarray, video_id: str, result: dict) -> None:
    waveform = torch.from_numpy(audio).unsqueeze(0)
    output = diarizer({"waveform": waveform, "sample_rate": SAMPLE_RATE})
    annotation = getattr(output, "speaker_diarization", output)  # pyannote 4 returns a DiarizeOutput wrapper
    result["turns"] = [{"start": turn.start, "end": turn.end, "speaker_label": speaker}
                       for turn, _, speaker in annotation.itertracks(yield_label=True)]


def watch_resources() -> None:
    """RAM and GPU memory every 30 s, so a session killed for memory leaves evidence in status.jsonl."""
    while True:
        try:
            with open("/proc/meminfo") as handle: info = dict(line.split(":", 1) for line in handle)
            used = (int(info["MemTotal"].split()[0]) - int(info["MemAvailable"].split()[0])) / 1048576
            gpu = [round(torch.cuda.memory_reserved(i) / 1073741824, 1) for i in range(gpus)]
            log(event="resources", ram_gb=round(used, 1), ram_total_gb=round(int(info["MemTotal"].split()[0]) / 1048576, 1), gpu_reserved_gb=gpu)
        except Exception as exc:
            log(event="resources", error=str(exc)[:100])
        time.sleep(30)


threading.Thread(target=watch_resources, daemon=True).start()
for video_id in BATCH:
    if time.time() - STARTED > TIME_BUDGET: log(event="stopped_for_time", remaining=BATCH[BATCH.index(video_id):]); break
    if (WORK / "transcripts" / f"{video_id}.json").exists(): continue
    began = time.time()
    try:
        path = download(video_id); log(event="stage", video=video_id, stage="audio", source=str(path)[:80])
        audio = decode(path); log(event="stage", video=video_id, stage="decoded", seconds=round(len(audio) / SAMPLE_RATE))
        minutes = round(len(audio) / SAMPLE_RATE / 60, 1)
        diarized: dict = {}; errors: list = []

        def run_diarization():
            try: diarize(audio, video_id, diarized)
            except Exception as exc: errors.append(f"{type(exc).__name__}: {exc}")
        worker = threading.Thread(target=run_diarization); worker.start()  # GPU 1, alongside transcription on GPU 0
        transcript = transcribe(audio, video_id); log(event="stage", video=video_id, stage="transcribed")
        worker.join(); log(event="stage", video=video_id, stage="diarized")
        (WORK / "transcripts" / f"{video_id}.json").write_text(json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf-8")
        if "turns" in diarized:
            (WORK / "diarization" / f"{video_id}.json").write_text(json.dumps({"video_id": video_id, "turns": diarized["turns"]}, indent=2), encoding="utf-8")
        log(event="done", video=video_id, audio_min=minutes, took_min=round((time.time() - began) / 60, 1),
            segments=len(transcript["segments"]), languages=transcript["detected_languages"],
            speaker_turns=len(diarized.get("turns", [])), diarize_error=errors[0] if errors else None)
    except Exception as exc:
        log(event="failed", video=video_id, error=f"{type(exc).__name__}: {str(exc)[-400:]}", trace=traceback.format_exc()[-600:])
    finally:
        for leftover in AUDIO.glob(f"{video_id}.*"): leftover.unlink(missing_ok=True)
log(event="batch_finished")
