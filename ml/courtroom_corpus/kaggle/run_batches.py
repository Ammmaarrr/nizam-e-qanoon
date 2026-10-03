"""Drive courtroom_corpus_gpu.py on Kaggle, batch after batch, until the whole playlist is processed.

Each round: pick the next unprocessed playlist videos, push the GPU script with that batch as a new version of the
private kernel, wait for it, download its outputs into ../kaggle_out/, record every video's result in
../kaggle_out/ledger.json, repeat. Safe to stop and restart: finished videos are skipped.

Usage:
    python run_batches.py --pilot            # the two shortest videos, to measure speed and check YouTube access
    python run_batches.py --hours 9          # keep going; each batch holds about this many hours of audio
Needs the Kaggle CLI (D:\\tools\\kaggle-venv) and a token in ~/.kaggle/access_token.
"""
import argparse
import base64
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
CORPUS = HERE.parent
OUT = CORPUS / "kaggle_out"
KAGGLE = r"D:\tools\kaggle-venv\Scripts\kaggle.exe"
USER = "ammmaaarrrr"
KERNEL = f"{USER}/nq-courtroom-transcribe"
DATASET = f"{USER}/nq-courtroom-models"


def kaggle(*args: str, check: bool = True) -> str:
    result = subprocess.run([KAGGLE, *args], capture_output=True, text=True, timeout=3600)
    if check and result.returncode != 0: raise RuntimeError(f"kaggle {' '.join(args[:2])}: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def ledger() -> dict:
    path = OUT / "ledger.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_ledger(data: dict) -> None:
    OUT.mkdir(exist_ok=True); (OUT / "ledger.json").write_text(json.dumps(data, indent=1), encoding="utf-8")


def next_batch(hours: float, pilot: bool) -> list[str]:
    videos = json.loads((CORPUS / "playlist_survey.json").read_text(encoding="utf-8"))
    done = {video for video, entry in ledger().items() if entry.get("event") == "done" or entry.get("attempts", 0) >= 2}
    todo = [video for video in videos if video["id"] not in done]
    if pilot: return [video["id"] for video in sorted(todo, key=lambda v: v.get("duration") or 0)[:2]]
    batch, total = [], 0.0
    for video in todo:
        if batch and total + (video.get("duration") or 0) / 3600 > hours: break
        batch.append(video["id"]); total += (video.get("duration") or 0) / 3600
    return batch


def push(batch: list[str]) -> None:
    build = OUT / "kernel_build"; shutil.rmtree(build, ignore_errors=True); build.mkdir(parents=True)
    source = (HERE / "courtroom_corpus_gpu.py").read_text(encoding="utf-8").replace("BATCH: list[str] = []", f"BATCH: list[str] = {batch!r}")
    # Kaggle drops the whole log when a script kernel crashes, so the job runs as a child process whose output is saved
    # to /kaggle/working/run.txt (downloaded with the results) and the kernel itself always ends cleanly.
    wrapper = ("import base64, pathlib, subprocess, sys\n"
               f"job = pathlib.Path('/kaggle/working/job.py'); job.write_bytes(base64.b64decode({base64.b64encode(source.encode('utf-8')).decode()!r}))\n"
               "with open('/kaggle/working/run.txt', 'w') as out:\n"
               "    code = subprocess.run([sys.executable, '-u', str(job)], stdout=out, stderr=subprocess.STDOUT).returncode\n"
               "print('job exit code', code); print(open('/kaggle/working/run.txt').read()[-8000:])\n")
    (build / "run_job.py").write_text(wrapper, encoding="utf-8")
    (build / "kernel-metadata.json").write_text(json.dumps({
        "id": KERNEL, "title": "nq-courtroom-transcribe", "code_file": "run_job.py", "language": "python",
        "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
        "dataset_sources": [DATASET], "competition_sources": [], "kernel_sources": []}, indent=1), encoding="utf-8")
    print(kaggle("kernels", "push", "-p", str(build)).strip())


def wait() -> str:
    while True:
        status = kaggle("kernels", "status", KERNEL, check=False).strip()
        state = next((word for word in ("complete", "error", "cancel") if word in status.lower()), None)
        print(time.strftime("%H:%M"), status[-120:], flush=True)
        if state: return state
        time.sleep(120)


def collect(batch: list[str]) -> list[dict]:
    landing = OUT / "download"; shutil.rmtree(landing, ignore_errors=True); landing.mkdir(parents=True, exist_ok=True)
    kaggle("kernels", "output", KERNEL, "-p", str(landing), check=False)
    for kind in ("transcripts", "diarization"):
        (OUT / kind).mkdir(exist_ok=True)
        for file in landing.rglob(f"{kind}/*.json"): shutil.copy2(file, OUT / kind / file.name)
    events = []
    for status_file in landing.rglob("status.jsonl"):
        events += [json.loads(line) for line in status_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    data = ledger()
    for video in batch:
        last = next((e for e in reversed(events) if e.get("video") == video), None)
        entry = data.get(video, {}); entry["attempts"] = entry.get("attempts", 0) + 1
        if last and last.get("event") == "done" and (OUT / "transcripts" / f"{video}.json").exists(): entry.update(last)
        elif last: entry.update(last)
        else: entry["event"] = "not_reached"
        data[video] = entry
    save_ledger(data)
    return events


def main() -> None:
    parser = argparse.ArgumentParser(); parser.add_argument("--pilot", action="store_true"); parser.add_argument("--hours", type=float, default=9.0)
    args = parser.parse_args()
    while True:
        batch = next_batch(args.hours, args.pilot)
        if not batch: print("Playlist finished."); return
        print(f"Batch of {len(batch)}: {batch}", flush=True)
        push(batch); state = wait(); events = collect(batch)
        for event in events:
            if event.get("event") in ("setup", "models_loaded", "done", "failed", "stopped_for_time"): print("  ", json.dumps(event)[:300], flush=True)
        if state != "complete": print(f"Kernel ended with state {state}; see kaggle_out/download for its log.")
        if args.pilot or state != "complete": return


if __name__ == "__main__":
    sys.exit(main())
