"""Fine-tune the courtroom style model on a free Kaggle GPU: upload the SFT data, train, compare base vs adapter, download.

    python run_finetune.py                    # upload data, push the kernel, wait, download to ../../models/courtroom_style
    python run_finetune.py --langs en,mixed   # which turn languages to train on (default; Urdu-script turns are the noisiest)
    python run_finetune.py --collect-only     # just download the output of the last run

Uses ml/data/courtroom/{train,eval}.jsonl (09_build_sft.py) and ml/training/train_courtroom_lora.py, shipped as the PRIVATE
Kaggle dataset nq-courtroom-sft. Needs the Kaggle CLI (D:\\tools\\kaggle-venv) and a token in ~/.kaggle/access_token, like run_batches.py.
Result: ml/models/courtroom_style/{adapter/, train_metrics.json, compare_report.md, run.txt}.
"""
import argparse
import base64
import json
import shutil
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).parent
ML = HERE.parents[1]
DATA = ML / "data" / "courtroom"
TRAINER = ML / "training" / "train_courtroom_lora.py"
BUILD = HERE / "finetune_build"  # git-ignored scratch
LANDING = ML / "models" / "courtroom_style"  # replaced by courtroom_style_<tag> when --tag is given
KAGGLE = r"D:\tools\kaggle-venv\Scripts\kaggle.exe"
USER = "ammmaaarrrr"
KERNEL = f"{USER}/nq-courtroom-finetune"
DATASET = f"{USER}/nq-courtroom-sft"

JOB = r'''
import os, pathlib, shutil, subprocess, sys
os.environ["CUDA_VISIBLE_DEVICES"] = "0"  # one T4 is enough for a 4B model in 4-bit; avoids naive model-parallel splitting
work = pathlib.Path("/kaggle/working")
def find(name):  # the dataset mount point differs between Kaggle runtimes, so search for the file
    return next(pathlib.Path("/kaggle/input").rglob(name))
(work / "ml/training").mkdir(parents=True, exist_ok=True)
(work / "ml/data/courtroom").mkdir(parents=True, exist_ok=True)
shutil.copy(find("train_courtroom_lora.py"), work / "ml/training/")
for name in ("train.jsonl", "eval.jsonl"):
    shutil.copy(find(name), work / "ml/data/courtroom" / name)
def run(*args):
    print("+", *args, flush=True)
    return subprocess.run([sys.executable, "-u", *args]).returncode
trainer = str(work / "ml/training/train_courtroom_lora.py")
run("-m", "pip", "install", "-q", "transformers>=4.51", "peft", "bitsandbytes>=0.43", "accelerate", "datasets")
code = run(trainer, "--langs", "@LANGS@", *@EXTRA@)
if code == 0:
    run(trainer, "--langs", "@LANGS@", "--compare", *@EXTRA@)
for ckpt in (work / "ml/models/courtroom_style").glob("checkpoint-*"):
    shutil.rmtree(ckpt, ignore_errors=True)  # keep the downloadable output small: adapter + reports only
print("train exit code", code)
'''


def kaggle(*args: str, check: bool = True) -> str:
    for attempt in range(6):  # the home connection drops now and then: retry before giving up
        result = subprocess.run([KAGGLE, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=6 * 3600)
        if result.returncode == 0 or not check:
            break
        print(f"  kaggle {args[0]} {args[1]} failed (attempt {attempt + 1}); retrying in {attempt + 1} min", flush=True)
        time.sleep(60 * (attempt + 1))
    if check and result.returncode != 0:
        raise RuntimeError(f"kaggle {' '.join(args[:2])}: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def upload() -> None:
    folder = BUILD / "dataset"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for name in ("train.jsonl", "eval.jsonl"):
        shutil.copy2(DATA / name, folder / name)
    shutil.copy2(TRAINER, folder / TRAINER.name)
    (folder / "dataset-metadata.json").write_text(json.dumps({"title": "nq-courtroom-sft", "id": DATASET,
                                                               "licenses": [{"name": "other"}]}), encoding="utf-8")
    exists = subprocess.run([KAGGLE, "datasets", "status", DATASET], capture_output=True, text=True).returncode == 0
    if exists:
        kaggle("datasets", "version", "-p", str(folder), "-m", "courtroom sft data")
    else:
        kaggle("datasets", "create", "-p", str(folder))  # private unless --public is given
    while "ready" not in kaggle("datasets", "status", DATASET, check=False).lower():
        time.sleep(20)
    print("dataset ready", flush=True)


def push(langs: str, extra: list) -> None:
    build = BUILD / "kernel"
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir(parents=True)
    source = JOB.replace("@LANGS@", langs).replace("@EXTRA@", repr(extra))
    # Kaggle drops the whole log when a script kernel crashes: run the job as a child process, save its output to run.txt.
    wrapper = ("import base64, pathlib, subprocess, sys\n"
               f"job = pathlib.Path('/kaggle/working/job.py'); job.write_bytes(base64.b64decode({base64.b64encode(source.encode()).decode()!r}))\n"
               "with open('/kaggle/working/run.txt', 'w') as out:\n"
               "    code = subprocess.run([sys.executable, '-u', str(job)], stdout=out, stderr=subprocess.STDOUT).returncode\n"
               "print('job exit code', code); print(open('/kaggle/working/run.txt').read()[-8000:])\n")
    (build / "run_job.py").write_text(wrapper, encoding="utf-8")
    (build / "kernel-metadata.json").write_text(json.dumps({
        "id": KERNEL, "title": "nq-courtroom-finetune", "code_file": "run_job.py", "language": "python",
        "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
        "dataset_sources": [DATASET], "competition_sources": [], "kernel_sources": []}, indent=1), encoding="utf-8")
    print(kaggle("kernels", "push", "-p", str(build)).strip(), flush=True)


def wait() -> str:
    while True:
        status = kaggle("kernels", "status", KERNEL, check=False).strip()
        state = next((w for w in ("complete", "error", "cancel") if w in status.lower()), None)
        print(time.strftime("%H:%M"), status[-70:], flush=True)
        if state:
            return state
        time.sleep(300)


def collect() -> None:
    landing = BUILD / "download"
    shutil.rmtree(landing, ignore_errors=True)
    landing.mkdir(parents=True)
    kaggle("kernels", "output", KERNEL, "-p", str(landing), check=False)
    LANDING.mkdir(parents=True, exist_ok=True)
    for path in landing.rglob("*"):
        if path.is_file():
            target = LANDING / path.relative_to(landing / "ml" / "models" / "courtroom_style") if "courtroom_style" in path.parts else LANDING / path.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    print(f"output in {LANDING} (see run.txt, compare_report.md, train_metrics.json)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--langs", default="en,mixed")
    parser.add_argument("--collect-only", action="store_true")
    parser.add_argument("--lr", default=None, help="learning rate (trainer default 1e-4)")
    parser.add_argument("--epochs", default=None)
    parser.add_argument("--tag", default=None, help="download to ml/models/courtroom_style_<tag>")
    args = parser.parse_args()
    global LANDING
    if args.tag:
        LANDING = ML / "models" / f"courtroom_style_{args.tag}"
    extra = (["--lr", args.lr] if args.lr else []) + (["--epochs", args.epochs] if args.epochs else [])
    if not args.collect_only:
        upload()
        push(args.langs, extra)
        print("kernel state:", wait())
    collect()


if __name__ == "__main__":
    main()
