"""Speaker diarization with pyannote.audio -- who spoke when, not who they are.

pyannote only outputs anonymous labels like SPEAKER_00, SPEAKER_01; mapping
those to "judge" / "counsel for X" happens in 04_clean_format.py via a
hand-written roster, because there is no reliable way to infer courtroom
role from voice alone.

Requires a Hugging Face token with access accepted for
pyannote/speaker-diarization-3.1 (https://huggingface.co/pyannote/speaker-diarization-3.1):
    set HF_TOKEN=hf_...

Usage:
    python 03_diarize.py
"""
import json
import os
import pathlib

HERE = pathlib.Path(__file__).parent
RAW_DIR = HERE / "raw"
OUT_DIR = HERE / "diarization"

# torchcodec (pyannote's audio backend) needs cuBLAS/cuDNN (bundled with torch, but not
# on PATH by default) and real shared FFmpeg DLLs (avcodec/avformat/avutil/swresample --
# the winget "full_build" ffmpeg.exe is statically linked and doesn't ship these). Both
# must be on PATH before torch/pyannote import, or CUDA and audio decoding fail.
os.environ["PATH"] = os.pathsep.join([
    str(HERE / ".venv" / "Lib" / "site-packages" / "torch" / "lib"),
    str(HERE / "downloads" / "ffmpeg-shared-extracted" / "ffmpeg-9.0.2-full_build-shared" / "bin"),
    os.environ.get("PATH", ""),
])

import torch
from pyannote.audio import Pipeline


def diarize_all() -> None:
    token = os.environ.get("HF_TOKEN")
    if not token:
        raise SystemExit("Set HF_TOKEN to a Hugging Face token with pyannote/speaker-diarization-3.1 access.")

    OUT_DIR.mkdir(exist_ok=True)
    pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1", token=token)
    # Unlike faster-whisper (blocked by ctranslate2 dropping Maxwell/CC 5.0 support in
    # its CUDA 12 wheels), pyannote is plain PyTorch, which does support this GPU.
    if torch.cuda.is_available():
        pipeline.to(torch.device("cuda"))
        print("Diarizing on GPU:", torch.cuda.get_device_name(0))
    else:
        print("CUDA not available, diarizing on CPU")

    audio_files = sorted(RAW_DIR.glob("*.m4a"))
    if not audio_files:
        print(f"No audio found in {RAW_DIR}. Run 01_download_audio.py first.")
        return

    for audio_path in audio_files:
        video_id = audio_path.stem
        out_path = OUT_DIR / f"{video_id}.json"
        if out_path.exists():
            print(f"Skipping {video_id} (already diarized)")
            continue

        print(f"Diarizing {video_id} ...")
        diarization = pipeline(str(audio_path)).speaker_diarization
        turns = [
            {"start": turn.start, "end": turn.end, "speaker_label": speaker}
            for turn, _, speaker in diarization.itertracks(yield_label=True)
        ]
        out_path.write_text(json.dumps({"video_id": video_id, "turns": turns}, indent=2), encoding="utf-8")
        print(f"Wrote {out_path} ({len(turns)} speaker turns)")


if __name__ == "__main__":
    diarize_all()
