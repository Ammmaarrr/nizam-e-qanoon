"""Run the opposing-lawyer scenarios through the real counsel pipeline (simulation/service/app/counsel.py) on a Kaggle GPU.

    python run_counsel_pipeline_kaggle.py --tag pipeline

Ships counsel.py, packet.py, case_rag.py, models.py and the Ahmed packet files (flat; Kaggle skips sub-folders), rebuilds the package in the
notebook, and drives plain Qwen3-4B through retrieve -> alert -> generate -> check -> retry -> fallback for each scenario. Output:
../counsel_results_<tag>.json, same layout as the other counsel result files plus attempts / source / violations per reply.
"""
import argparse
import importlib.util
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
KERNEL, DATASET = f"{USER}/nq-courtroom-pipeline-run", f"{USER}/nq-courtroom-pipeline"
BUILD = HERE / "pipeline_build"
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
import os
os.environ["NQ_URDU_TRANSLATE"] = "nllb"
from service.app.counsel import CounselContext, respond
from service.app.translate import nllb_translator
from service.app.packet import CasePacket
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
cfg = json.loads(find("pipeline_config.json").read_text(encoding="utf-8"))
packet = CasePacket.load(case_dir)
ctx = CounselContext(packet, CaseRag(packet), lean=bool(cfg.get("lean")))
MODEL = cfg.get("model", "Qwen/Qwen3-4B")
tok = AutoTokenizer.from_pretrained(MODEL)
quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
model = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=quant, device_map={"": 0}, dtype=torch.float16)
translator = nllb_translator()
torch.manual_seed(cfg.get("seed", 7))
def generate(system, user):
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    ids = tok(tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False), return_tensors="pt", add_special_tokens=False).to("cuda:0")
    out = model.generate(**ids, max_new_tokens=300, do_sample=True, temperature=0.7, top_p=0.9, repetition_penalty=1.1)
    return tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()
results = []
for sid, goal, turns in cfg["scenarios"]:
    transcript, replies, meta = [], [], []
    for user_turn in turns:
        transcript.append({"speaker": "student", "text": user_turn})
        reply = respond(ctx, generate, transcript, translate=translator)
        transcript.append({"speaker": "state_counsel", "text": reply.text})
        replies.append(reply.text)
        meta.append({"source": reply.source, "attempts": reply.attempts, "violations": reply.violations, "alerts": reply.alerts, "authority_ids": reply.authority_ids, "rejected": reply.rejected, "english": reply.english})
    results.append({"scenario": sid, "goal": goal, "model": "PIPELINE", "format": "pipeline", "user_turns": turns, "replies": replies, "meta": meta})
    print("done", sid, flush=True)
pathlib.Path("/kaggle/working/counsel_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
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
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--lean", action="store_true")
    parser.add_argument("--model", default="Qwen/Qwen3-4B")
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("counsel_scenarios", CORPUS / "counsel_scenarios.py")
    scen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scen)
    shutil.rmtree(BUILD, ignore_errors=True)
    data = BUILD / "dataset"
    data.mkdir(parents=True)
    for name in APP_FILES:
        shutil.copy2(SIM / "service" / "app" / name, data / name)
    for name in PACKET_FILES:
        shutil.copy2(SIM / "legal" / "cases" / "ahmed_appeal" / name, data / name)
    (data / "pipeline_config.json").write_text(json.dumps({"scenarios": scen.SCENARIOS, "seed": args.seed, "lean": args.lean, "model": args.model}, ensure_ascii=False), encoding="utf-8")
    (data / "dataset-metadata.json").write_text(json.dumps({"title": "nq-courtroom-pipeline", "id": DATASET, "licenses": [{"name": "other"}]}), encoding="utf-8")
    exists = subprocess.run([KAGGLE, "datasets", "status", DATASET], capture_output=True, text=True).returncode == 0
    kaggle(*(["datasets", "version", "-p", str(data), "-m", args.tag] if exists else ["datasets", "create", "-p", str(data)]))
    while "ready" not in kaggle("datasets", "status", DATASET, check=False).lower():
        time.sleep(20)
    kernel = BUILD / "kernel"
    kernel.mkdir()
    job = JOB.replace("@APP_FILES@", repr(list(APP_FILES))).replace("@PACKET_FILES@", repr(list(PACKET_FILES)))
    (kernel / "run_job.py").write_text(job, encoding="utf-8")
    (kernel / "kernel-metadata.json").write_text(json.dumps({"id": KERNEL, "title": "nq-courtroom-pipeline-run", "code_file": "run_job.py",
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
    found = next(landing.rglob("counsel_results.json"), None)
    if found:
        shutil.copy2(found, CORPUS / f"counsel_results_{args.tag}.json")
        print("wrote", CORPUS / f"counsel_results_{args.tag}.json")
    else:
        print("no results; see", landing)


if __name__ == "__main__":
    main()
