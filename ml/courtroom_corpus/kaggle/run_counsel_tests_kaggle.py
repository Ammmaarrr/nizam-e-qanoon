"""Run the opposing-lawyer scenarios (../counsel_scenarios.py) on a Kaggle GPU: plain Qwen3-4B vs a tuned adapter, with and without the case file.

    python run_counsel_tests_kaggle.py --adapter ../../models/courtroom_style/adapter --tag v1
Output: ../counsel_results_<tag>.json (transcripts); analyse with ../counsel_test_report.py.
Conditions per scenario: BASE/ADAPTER x TRAIN-FORMAT (hearing-so-far prompt, no case file) / GROUNDED (case file + rules in the system prompt).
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
KAGGLE = r"D:\tools\kaggle-venv\Scripts\kaggle.exe"
USER = "ammmaaarrrr"
KERNEL, DATASET = f"{USER}/nq-courtroom-counsel-run", f"{USER}/nq-courtroom-counsel"
BUILD = HERE / "counsel_build"

JOB = r'''
import json, pathlib, subprocess, sys, torch
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "transformers>=4.51", "peft", "bitsandbytes>=0.43", "accelerate"])
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import PeftModel
inp = pathlib.Path("/kaggle/input")
cfg = json.loads(next(inp.rglob("counsel_config.json")).read_text(encoding="utf-8"))
adapter_dir = next(inp.rglob("adapter_config.json")).parent
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-4B")
quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
base = AutoModelForCausalLM.from_pretrained("Qwen/Qwen3-4B", quantization_config=quant, device_map={"": 0}, dtype=torch.float16)
model = PeftModel.from_pretrained(base, str(adapter_dir))
torch.manual_seed(7)
def generate(system, user, adapter):
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    ids = tok(tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False), return_tensors="pt", add_special_tokens=False).to("cuda:0")
    kw = dict(max_new_tokens=200, do_sample=True, temperature=0.7, top_p=0.9, repetition_penalty=1.1)
    if adapter:
        out = model.generate(**ids, **kw)
    else:
        with model.disable_adapter():
            out = model.generate(**ids, **kw)
    return tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()
results = []
for sid, goal, turns in cfg["scenarios"]:
    for adapter in (False, True):
        for fmt in ("train", "grounded"):
            lines, replies = [], []
            for user_turn in turns:
                if fmt == "train":
                    lines.append("[Counsel]: " + user_turn)
                    user = "Hearing so far:\n" + "\n".join(lines[-6:]) + "\n\nContinue as the Counsel."
                    system = cfg["train_system"]
                else:
                    lines.append("[Appellant's counsel]: " + user_turn)
                    user = "Hearing so far:\n" + "\n".join(lines[-6:]) + "\n\nContinue as the State counsel."
                    system = cfg["grounded_system"]
                reply = generate(system, user, adapter)
                replies.append(reply)
                lines.append(("[Counsel]: " if fmt == "train" else "[State counsel]: ") + reply.replace("\n", " ")[:700])
            results.append({"scenario": sid, "goal": goal, "model": "ADAPTER" if adapter else "BASE", "format": fmt, "user_turns": turns, "replies": replies})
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
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    def load(name):
        spec = importlib.util.spec_from_file_location(name, CORPUS / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    sft, scen = load("09_build_sft"), load("counsel_scenarios")
    shutil.rmtree(BUILD, ignore_errors=True)
    data = BUILD / "dataset"
    data.mkdir(parents=True)
    for name in ("adapter_config.json", "adapter_model.safetensors"):
        shutil.copy2(args.adapter / name, data / name)  # flat: Kaggle skips sub-folders
    (data / "counsel_config.json").write_text(json.dumps({"scenarios": scen.SCENARIOS, "train_system": sft.SYSTEM["counsel"],
        "grounded_system": scen.GROUNDED_SYSTEM}, ensure_ascii=False), encoding="utf-8")
    (data / "dataset-metadata.json").write_text(json.dumps({"title": "nq-courtroom-counsel", "id": DATASET, "licenses": [{"name": "other"}]}), encoding="utf-8")
    exists = subprocess.run([KAGGLE, "datasets", "status", DATASET], capture_output=True, text=True).returncode == 0
    kaggle(*(["datasets", "version", "-p", str(data), "-m", args.tag] if exists else ["datasets", "create", "-p", str(data)]))
    while "ready" not in kaggle("datasets", "status", DATASET, check=False).lower():
        time.sleep(20)
    kernel = BUILD / "kernel"
    kernel.mkdir()
    (kernel / "run_job.py").write_text(JOB, encoding="utf-8")
    (kernel / "kernel-metadata.json").write_text(json.dumps({"id": KERNEL, "title": "nq-courtroom-counsel-run", "code_file": "run_job.py",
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
