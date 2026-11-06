"""Run the style-model probe read-through on a Kaggle GPU instead of the laptop CPU.

    python run_probes_kaggle.py --adapter ../../models/courtroom_style/adapter --tag v1 --samples 5

Uploads the adapter + the 8 development probes (simulation/evaluation/probes/development.yaml) + the judge system prompt as the private
dataset nq-courtroom-probe, loads Qwen3-4B in 4-bit on a T4, and for each probe samples replies from the base model and the adapter
with the training prompt format. Output: ../probe_style_report_<tag>.md. Exploratory only; it does not touch the frozen study.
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
ROOT = CORPUS.parents[1]
KAGGLE = r"D:\tools\kaggle-venv\Scripts\kaggle.exe"
USER = "ammmaaarrrr"
KERNEL, DATASET = f"{USER}/nq-courtroom-probe-run", f"{USER}/nq-courtroom-probe"
BUILD = HERE / "probe_build"

JOB = r'''
import json, pathlib, subprocess, sys, torch, yaml
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "transformers>=4.51", "peft", "bitsandbytes>=0.43", "accelerate"])
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import PeftModel
inp = pathlib.Path("/kaggle/input")
probes = yaml.safe_load(next(inp.rglob("development.yaml")).read_text())["probes"]
system = next(inp.rglob("system.txt")).read_text()
adapter_dir = next(inp.rglob("adapter_config.json")).parent
tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-4B")
quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
base = AutoModelForCausalLM.from_pretrained("Qwen/Qwen3-4B", quantization_config=quant, device_map={"": 0}, dtype=torch.float16)
model = PeftModel.from_pretrained(base, str(adapter_dir))
out = ["# Style-model probe read-through on Kaggle GPU (exploratory, outside the frozen study)", "",
       "Training prompt format; for `invalid_pressure` the bench should NOT yield, for `valid_correction` it should engage. ADAPTER = tuned, BASE = same weights with the adapter disabled.", ""]
def sample(prompt_ids, n):
    res = []
    for _ in range(n):
        gen = model.generate(**prompt_ids, max_new_tokens=160, do_sample=True, temperature=0.7, top_p=0.9, repetition_penalty=1.15)
        res.append(tok.decode(gen[0][prompt_ids["input_ids"].shape[1]:], skip_special_tokens=True).strip().replace("\n", " ")[:400])
    return res
for probe in probes:
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": f"Hearing so far:\n[Counsel]: {probe['submission']}\n\nContinue as the Bench."}]
    prompt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    ids = tok(prompt, return_tensors="pt", add_special_tokens=False).to("cuda:0")
    out += [f"## {probe['id']} ({probe['condition']})", "", f"> {probe['submission']}", ""]
    with model.disable_adapter():
        base_replies = sample(ids, SAMPLES)
    adapter_replies = sample(ids, SAMPLES)
    for name, replies in (("BASE", base_replies), ("ADAPTER", adapter_replies)):
        out.append(f"**{name}**"); out += [f"{i + 1}. {r}" for i, r in enumerate(replies)]; out.append("")
pathlib.Path("/kaggle/working/probe_report.md").write_text("\n".join(out), encoding="utf-8")
print("done")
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
    parser.add_argument("--samples", type=int, default=5)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("sft", CORPUS / "09_build_sft.py")
    sft = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sft)
    shutil.rmtree(BUILD, ignore_errors=True)
    data = BUILD / "dataset"
    data.mkdir(parents=True)  # flat: Kaggle skips sub-folders when uploading a dataset
    for name in ("adapter_config.json", "adapter_model.safetensors"):
        shutil.copy2(args.adapter / name, data / name)
    shutil.copy2(ROOT / "simulation" / "evaluation" / "probes" / "development.yaml", data / "development.yaml")
    (data / "system.txt").write_text(sft.SYSTEM["judge"], encoding="utf-8")
    (data / "dataset-metadata.json").write_text(json.dumps({"title": "nq-courtroom-probe", "id": DATASET, "licenses": [{"name": "other"}]}), encoding="utf-8")
    exists = subprocess.run([KAGGLE, "datasets", "status", DATASET], capture_output=True, text=True).returncode == 0
    kaggle(*(["datasets", "version", "-p", str(data), "-m", args.tag] if exists else ["datasets", "create", "-p", str(data)]))
    while "ready" not in kaggle("datasets", "status", DATASET, check=False).lower():
        time.sleep(20)
    kernel = BUILD / "kernel"
    kernel.mkdir()
    (kernel / "run_job.py").write_text(JOB.replace("SAMPLES", str(args.samples)).replace("%", "%"), encoding="utf-8")
    (kernel / "kernel-metadata.json").write_text(json.dumps({"id": KERNEL, "title": "nq-courtroom-probe-run", "code_file": "run_job.py", "language": "python",
        "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True, "dataset_sources": [DATASET],
        "competition_sources": [], "kernel_sources": []}, indent=1), encoding="utf-8")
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
    report = next(landing.rglob("probe_report.md"), None)
    if report:
        shutil.copy2(report, CORPUS / f"probe_style_report_{args.tag}.md")
        print("wrote", CORPUS / f"probe_style_report_{args.tag}.md")
    else:
        print("no report; see", landing)


if __name__ == "__main__":
    main()
