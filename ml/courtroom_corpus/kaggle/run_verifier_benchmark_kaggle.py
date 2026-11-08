"""Run the legal verifier (simulation/service/app/counsel.py: verifier_prompt / parse_verdict) over the hand-labelled benchmark on a Kaggle GPU.

    python run_verifier_benchmark_kaggle.py --tag v1

Output: ../verifier_results_<tag>.json with, per benchmark reply, my label (wrong / ok) and the verifier's problems; score it with ../score_verifier.py.
Plain Qwen3-4B (4-bit), greedy decoding, no adapter.
"""
import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).parent
CORPUS = HERE.parent
SIM = CORPUS.parents[1] / "simulation"
KAGGLE = r"D:\tools\kaggle-venv\Scripts\kaggle.exe"
USER = "ammmaaarrrr"
KERNEL, DATASET = f"{USER}/nq-courtroom-verifier-run", f"{USER}/nq-courtroom-verifier"
BUILD = HERE / "verifier_build"
APP_FILES = ("counsel.py", "packet.py", "case_rag.py", "models.py", "translate.py")
PACKET_FILES = ("agreed_record.md", "authorities.yaml", "burden_map.yaml", "disputed_issues.yaml", "overview.md", "reviewer_signoff.md")

JOB = r'''
import json, pathlib, shutil, subprocess, sys, torch
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "transformers>=4.51", "bitsandbytes>=0.43", "accelerate", "pyyaml", "pydantic>=2"])
inp = pathlib.Path("/kaggle/input")
def find(name):
    return next(inp.rglob(name))
root = pathlib.Path("/kaggle/working/sim")
app = root / "service" / "app"
case_dir = root / "legal" / "cases" / "ahmed_appeal"
app.mkdir(parents=True, exist_ok=True)
case_dir.mkdir(parents=True, exist_ok=True)
(root / "service" / "__init__.py").write_text("")
(app / "__init__.py").write_text("")
for name in @APP_FILES@:
    shutil.copy(find(name), app / name)
for name in @PACKET_FILES@:
    shutil.copy(find(name), case_dir / name)
sys.path.insert(0, str(root))
from service.app.case_rag import CaseRag
from service.app.counsel import CounselContext, parse_verdict, verifier_prompt
from service.app.packet import CasePacket
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
packet = CasePacket.load(case_dir)
ctx = CounselContext(packet, CaseRag(packet))
bench = json.loads(find("legal_benchmark.json").read_text(encoding="utf-8"))["items"]
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-4B")
quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
model = AutoModelForCausalLM.from_pretrained("Qwen/Qwen3-4B", quantization_config=quant, device_map={"": 0}, dtype=torch.float16)
def ask(system, user):
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    ids = tok(tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False), return_tensors="pt", add_special_tokens=False).to("cuda:0")
    out = model.generate(**ids, max_new_tokens=300, do_sample=False)
    return tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()
results = []
for item in bench:
    raw = ask(*verifier_prompt(ctx, item["reply"]))
    results.append({"id": item["id"], "label": item["label"], "problems": parse_verdict(raw), "raw": raw[:600]})
    print("done", item["id"], item["label"], results[-1]["problems"], flush=True)
pathlib.Path("/kaggle/working/verifier_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
print("finished")
'''


def kaggle(*args, check=True):
    for attempt in range(6):
        result = subprocess.run([KAGGLE, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=6 * 3600)
        if result.returncode == 0 or not check:
            break
        time.sleep(60 * (attempt + 1))
    if check and result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return result.stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    shutil.rmtree(BUILD, ignore_errors=True)
    data = BUILD / "dataset"
    data.mkdir(parents=True)
    for name in APP_FILES:
        shutil.copy2(SIM / "service" / "app" / name, data / name)
    for name in PACKET_FILES:
        shutil.copy2(SIM / "legal" / "cases" / "ahmed_appeal" / name, data / name)
    shutil.copy2(CORPUS / "legal_benchmark.json", data / "legal_benchmark.json")
    (data / "dataset-metadata.json").write_text(json.dumps({"title": "nq-courtroom-verifier", "id": DATASET, "licenses": [{"name": "other"}]}), encoding="utf-8")
    exists = subprocess.run([KAGGLE, "datasets", "status", DATASET], capture_output=True, text=True).returncode == 0
    kaggle(*(["datasets", "version", "-p", str(data), "-m", args.tag] if exists else ["datasets", "create", "-p", str(data)]))
    while "ready" not in kaggle("datasets", "status", DATASET, check=False).lower():
        time.sleep(20)
    kernel = BUILD / "kernel"
    kernel.mkdir()
    job = JOB.replace("@APP_FILES@", repr(list(APP_FILES))).replace("@PACKET_FILES@", repr(list(PACKET_FILES)))
    (kernel / "run_job.py").write_text(job, encoding="utf-8")
    (kernel / "kernel-metadata.json").write_text(json.dumps({"id": KERNEL, "title": "nq-courtroom-verifier-run", "code_file": "run_job.py",
        "language": "python", "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
        "dataset_sources": [DATASET], "competition_sources": [], "kernel_sources": []}, indent=1), encoding="utf-8")
    print(kaggle("kernels", "push", "-p", str(kernel)).strip(), flush=True)
    while True:
        status = kaggle("kernels", "status", KERNEL, check=False)
        print(time.strftime("%H:%M"), status.strip()[-60:], flush=True)
        if any(w in status.lower() for w in ("complete", "error", "cancel")):
            break
        time.sleep(60)
    landing = BUILD / "download"
    landing.mkdir(exist_ok=True)
    kaggle("kernels", "output", KERNEL, "-p", str(landing), check=False)
    found = next(landing.rglob("verifier_results.json"), None)
    if found:
        shutil.copy2(found, CORPUS / f"verifier_results_{args.tag}.json")
        print("wrote", CORPUS / f"verifier_results_{args.tag}.json")
    else:
        print("no results; see", landing)


if __name__ == "__main__":
    main()
