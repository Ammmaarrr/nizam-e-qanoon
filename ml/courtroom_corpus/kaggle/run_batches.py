"""Drive courtroom_corpus_gpu.py on Kaggle, batch after batch, until the whole playlist is processed.

YouTube blocks Kaggle's servers ("Sign in to confirm you're not a bot"), so each round:
1. picks the next unprocessed playlist videos (about --hours of audio),
2. downloads them on this laptop and shrinks them to 16 kHz mono Opus (~11 MB per hour; Whisper works at 16 kHz),
3. uploads that batch as a new version of the PRIVATE Kaggle dataset nq-courtroom-audio and waits until it is ready,
4. pushes the GPU script with the batch as a new version of the private kernel and waits for it,
5. downloads its outputs into ../kaggle_out/ and records each video in ../kaggle_out/ledger.json,
6. deletes the uploaded copies of finished videos from the laptop.
Safe to stop and restart: finished videos are skipped, already-compressed audio is reused.

Usage:
    python run_batches.py --pilot            # the two shortest unprocessed videos
    python run_batches.py --hours 20         # keep going until the playlist is done
Needs the Kaggle CLI (D:\\tools\\kaggle-venv), a token in ~/.kaggle/access_token, ffmpeg on PATH and yt-dlp in ../.venv.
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
AUDIO = CORPUS / "kaggle_audio"  # git-ignored: compressed audio waiting to be uploaded
YT_DLP = CORPUS / ".venv" / "Scripts" / "yt-dlp.exe"
KAGGLE = r"D:\tools\kaggle-venv\Scripts\kaggle.exe"
USER = "ammmaaarrrr"
KERNEL = f"{USER}/nq-courtroom-transcribe"
MODELS = f"{USER}/nq-courtroom-models"
AUDIO_DATASET = f"{USER}/nq-courtroom-audio"


def kaggle(*args: str, check: bool = True) -> str:
    for attempt in range(6):  # the home connection drops now and then (DNS failures): retry before giving up
        result = subprocess.run([KAGGLE, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=6 * 3600)
        if result.returncode == 0 or not check: break
        print(f"  kaggle {args[0]} {args[1]} failed (attempt {attempt + 1}); retrying in {attempt + 1} min", flush=True)
        time.sleep(60 * (attempt + 1))
    if check and result.returncode != 0: raise RuntimeError(f"kaggle {' '.join(args[:2])}: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def ledger() -> dict:
    path = OUT / "ledger.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_ledger(data: dict) -> None:
    OUT.mkdir(exist_ok=True); (OUT / "ledger.json").write_text(json.dumps(data, indent=1), encoding="utf-8")


def next_batch(hours: float, pilot: bool, ready_only: bool = False) -> list[str]:
    videos = json.loads((CORPUS / "playlist_survey.json").read_text(encoding="utf-8"))
    skip = {video for video, entry in ledger().items() if entry.get("event") == "done" or entry.get("attempts", 0) >= 3}
    todo = [video for video in videos if video["id"] not in skip]
    if ready_only:  # a separate preparer is downloading: take only audio it has finished
        todo = [video for video in todo if (AUDIO / "upload" / f"{video['id']}.opus").exists()]
    if pilot: return [video["id"] for video in sorted(todo, key=lambda v: v.get("duration") or 0)[:2]]
    batch, total = [], 0.0
    for video in todo:
        if batch and total + (video.get("duration") or 0) / 3600 > hours: break
        batch.append(video["id"]); total += (video.get("duration") or 0) / 3600
    return batch


def prepare(batch: list[str]) -> list[str]:
    """Download and compress on this laptop; returns the videos whose audio is ready."""
    upload = AUDIO / "upload"; upload.mkdir(parents=True, exist_ok=True); work = AUDIO / "work"; work.mkdir(exist_ok=True)
    ready = []
    for video in batch:
        target = upload / f"{video}.opus"
        local = next((CORPUS / "raw").glob(f"{video}.m4a"), None)  # audio kept from the earlier CPU runs
        if not target.exists() and local is not None:
            subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(local), "-ac", "1", "-ar", "16000",
                            "-c:a", "libopus", "-b:a", "24k", "-application", "voip", str(target)], capture_output=True)
        if not target.exists():
            for attempt in range(4):  # a dropped home connection (DNS failures) should not skip the hearing
                for leftover in work.glob(f"{video}.*"):
                    if not leftover.name.endswith(".part"): leftover.unlink()  # keep partial downloads: yt-dlp resumes them
                got = subprocess.run([str(YT_DLP), "-q", "--no-warnings", "-f", "bestaudio/best", "-o", str(work / f"{video}.%(ext)s"),
                                      f"https://www.youtube.com/watch?v={video}"], capture_output=True, text=True, timeout=3600)
                if got.returncode == 0: break
                print(f"  download attempt {attempt + 1} failed for {video}; retrying in {2 ** attempt} min", flush=True)
                time.sleep(60 * 2 ** attempt)
            source = next((f for f in work.glob(f"{video}.*") if not f.name.endswith(".part")), None)
            if got.returncode != 0 or source is None:
                print(f"  laptop download failed for {video}: {got.stderr.strip()[-200:]}", flush=True); continue
            shrink = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(source), "-ac", "1", "-ar", "16000",
                                     "-c:a", "libopus", "-b:a", "24k", "-application", "voip", str(target)], capture_output=True, text=True)
            source.unlink(missing_ok=True)
            if shrink.returncode != 0: target.unlink(missing_ok=True); print(f"  compression failed for {video}", flush=True); continue
        ready.append(video); print(f"  ready {video} ({target.stat().st_size // 1048576} MB)", flush=True)
    return ready


def upload(batch: list[str]) -> None:
    """The dataset version holds exactly this batch's audio (earlier batches are already transcribed)."""
    folder = AUDIO / "dataset"; shutil.rmtree(folder, ignore_errors=True); folder.mkdir(parents=True)
    for video in batch: shutil.copy2(AUDIO / "upload" / f"{video}.opus", folder / f"{video}.opus")  # prepared store stays intact
    (folder / "dataset-metadata.json").write_text(json.dumps({"title": "nq-courtroom-audio", "id": AUDIO_DATASET,
                                                               "licenses": [{"name": "other"}]}), encoding="utf-8")
    exists = subprocess.run([KAGGLE, "datasets", "status", AUDIO_DATASET], capture_output=True, text=True).returncode == 0
    began = time.time()
    if exists: kaggle("datasets", "version", "-p", str(folder), "-m", f"batch of {len(batch)}")
    else: kaggle("datasets", "create", "-p", str(folder))  # private unless --public is given
    while "ready" not in kaggle("datasets", "status", AUDIO_DATASET, check=False).lower(): time.sleep(30)
    print(f"  uploaded {len(batch)} files in {(time.time() - began) / 60:.0f} min", flush=True)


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
        "dataset_sources": [MODELS, AUDIO_DATASET], "competition_sources": [], "kernel_sources": []}, indent=1), encoding="utf-8")
    print(kaggle("kernels", "push", "-p", str(build)).strip(), flush=True)


def wait() -> str:
    while True:
        status = kaggle("kernels", "status", KERNEL, check=False).strip()
        state = next((word for word in ("complete", "error", "cancel") if word in status.lower()), None)
        print(time.strftime("%H:%M"), status[-60:], flush=True)
        if state: return state
        time.sleep(300)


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
        if last and last.get("event") == "done" and (OUT / "transcripts" / f"{video}.json").exists():
            entry.update(last); (AUDIO / "upload" / f"{video}.opus").unlink(missing_ok=True)
        elif last: entry.update(last)
        else: entry["event"] = "not_reached"
        data[video] = entry
    save_ledger(data)
    return events


def main() -> None:
    parser = argparse.ArgumentParser(); parser.add_argument("--pilot", action="store_true"); parser.add_argument("--hours", type=float, default=20.0)
    parser.add_argument("--ready-only", action="store_true", help="only take hearings whose audio a parallel preparer has finished")
    args = parser.parse_args()
    while True:
        if not next_batch(args.hours, args.pilot): print("Playlist finished."); return
        batch = next_batch(args.hours, args.pilot, args.ready_only)
        if not batch: print(time.strftime("%H:%M"), "waiting for prepared audio", flush=True); time.sleep(600); continue
        print(time.strftime("%H:%M"), f"Batch of {len(batch)}: {batch}", flush=True)
        batch = prepare(batch)
        if not batch: print("No audio could be prepared; stopping."); return
        upload(batch); push(batch); state = wait(); events = collect(batch)
        if state == "complete" and not any(e.get("event") == "batch_finished" for e in events):
            state = "crashed"  # Kaggle said complete but the job never reached its end: session killed (see resources events)
        for event in events:
            if event.get("event") in ("done", "failed", "stopped_for_time"): print("  ", json.dumps(event)[:220], flush=True)
        done = sum(1 for entry in ledger().values() if entry.get("event") == "done")
        print(f"Progress: {done} of 73 hearings done", flush=True)
        if state != "complete": print(f"Kernel ended with state {state}; see kaggle_out/download/run.txt."); return
        if args.pilot: return


if __name__ == "__main__":
    sys.exit(main())
