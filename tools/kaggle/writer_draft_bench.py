"""Does drafting, or using both cards on every word, make the writer faster on two T4s? (D-452) A private Kaggle job that
measures and serves nothing.

    python writer_draft_bench.py --kernel <user>/nq-writer-draft --prompts P.json --runs old:default,new:mtp3 --build DIR [--launch]

A run is SERVER:WAY. SERVER: old, the kept llama-server that serves today (D-451), or new, llama.cpp's own release build
NEW_TAG. WAY: default, or a key of WAYS. Every run answers the same golden-dev writer prompts, one at a time, at
temperature 0 with the writer's adapter, as D-449 did; the text, the timings, the drafts kept and each card's peak memory
are written after every reply. Reads are not comparable with a warm server's: each run starts its own.
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIVE = HERE.parents[1] / "ml" / "courtroom_corpus" / "kaggle" / "live_backend"
sys.path[:0] = [str(LIVE)]
import launch_live_qwen4 as live  # noqa: E402

NEW_TAG, NEW = live.DRAFT_TAG, live.DRAFT_BUILD          # the release the launcher drafts with (D-452)
MTP = "ggml-org/Qwen4-35B-A3B-GGUF@3491e7cd686ae33d406931faf76db98fc6cb9c06/mtp-Qwen4-35B-A3B-{}.gguf"
RED = f"{live.DRAFT_REPO}@{live.DRAFT_REV}/{live.DRAFT_FILE}"
# (RadixArk's own draft is not here: its published GGUFs do not say which layer output they read, dflash.target_feature_tap,
# and without it llama.cpp hands them another one and few tokens are kept, llama.cpp #33695)


def _draft(kind: str, file: str, n: int, p: float = 0.0) -> tuple[str, str]:
    return file, f" -md @DRAFT@ -ngld 999 -devd CUDA1 --spec-type {kind} --spec-draft-n-max {n}" + (f" --spec-draft-p-min {p}" if p else "")


WAYS = {"default": ("", ""), "tensor": ("", " @TENSOR@"),
        **{f"mtp{n}": _draft("draft-mtp", MTP.format("Q8_0"), n) for n in (1, 2, 3, 5)},
        "mtp3q4": _draft("draft-mtp", MTP.format("Q4_0"), 3), "mtp5p": _draft("draft-mtp", MTP.format("Q8_0"), 5, 0.6),
        **{f"red{n}": _draft("draft-dflash2", RED, n) for n in (3, 7)}, "red7p": _draft("draft-dflash2", RED, 7, 0.5)}

JOB = r'''
import base64, glob, gzip, hashlib, json, os, pathlib, subprocess, sys, threading, time, urllib.request, zlib
from concurrent.futures import ThreadPoolExecutor
C = json.loads(zlib.decompress(base64.b64decode("@CONFIG@")).decode())
OUT, TMP = pathlib.Path("/kaggle/working"), pathlib.Path("/kaggle/tmp")
TMP.mkdir(exist_ok=True)
def say(k, v): print("NQ_" + k + "=" + json.dumps(v, ensure_ascii=False), flush=True)
def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True)
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 24): h.update(b)
    return h.hexdigest()
say("STAGE", "fetching")
sh(sys.executable + " -m pip install -q 'huggingface_hub>=0.25'")
def hf(repo, rev, name):
    r = subprocess.run([sys.executable, "-c", "import sys; from huggingface_hub import hf_hub_download as d; print(d(sys.argv[1], sys.argv[3], "
                        "revision=sys.argv[2], cache_dir='/kaggle/tmp/hf'))", repo, rev, name], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[-600:])
    return r.stdout.strip().splitlines()[-1]
bins = {}
kept = glob.glob("/kaggle/input/**/" + C["kept_file"], recursive=True)
if kept and sha(kept[0]) == C["kept_sha"]:
    os.makedirs("/kaggle/tmp/llama.cpp/build", exist_ok=True)
    sh(f"tar xzf {kept[0]} -C /kaggle/tmp/llama.cpp/build"); bins["old"] = "/kaggle/tmp/llama.cpp/build/bin"
if any(r.startswith("new:") for r in C["runs"]):
    d = TMP / "new"; d.mkdir(exist_ok=True)
    for name, want in C["new"].items():
        sh(f"wget -q -O {TMP / name} https://github.com/ggml-org/llama.cpp/releases/download/{C['tag']}/{name}")
        if sha(TMP / name) != want: raise SystemExit("another sha256: " + name)
        sh(f"tar xzf {TMP / name} -C {d} --strip-components=1")
    bins["new"] = str(d)
for k, b in bins.items():
    r = subprocess.run([b + "/llama-server", "--list-devices"], capture_output=True, text=True, env=dict(os.environ, LD_LIBRARY_PATH=b + ":" + os.environ.get("LD_LIBRARY_PATH", "")))
    say("SERVER", {k: (r.returncode, (r.stdout + r.stderr)[-400:])})
model = [hf(C["repo"], C["rev"], f) for f in C["files"]][0]
lora = [f for f in glob.glob("/kaggle/input/**/" + C["lora"], recursive=True) if sha(f) == C["lora_sha"]][0]
out, peak = open(OUT / "draft_bench.jsonl", "w", encoding="utf-8"), [0, 0]
def used(): return [int(x) for x in sh("nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits").stdout.split()]
def watch():
    while True:
        try: peak[:] = [max(a, b) for a, b in zip(peak, used())]
        except Exception: pass
        time.sleep(1)
threading.Thread(target=watch, daemon=True).start()
def call(path, body=None):
    req = urllib.request.Request("http://127.0.0.1:8080" + path, json.dumps(body).encode() if body else None, {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=1800))
for n, run in enumerate(C["runs"]):
    server, way = run.split(":")
    if server not in bins: say("RUN", {"run": run, "started": False, "why": "no such server"}); continue
    file, flags = C["ways"][way]
    try:
        if file:
            head, name = file.rsplit("/", 1); repo, rev = head.split("@")
            flags = flags.replace("@DRAFT@", hf(repo, rev, name))
        cmd = C["cmd"].replace("@BIN@", bins[server]).replace("@MODEL@", model).replace("@LORA@", lora) + flags
        if "@TENSOR@" in cmd: cmd = cmd.replace(" @TENSOR@", "").replace("--split-mode layer", "--split-mode tensor")
        peak[:] = [0, 0]; log = OUT / f"server-{n}-{server}-{way}.log"; t = time.time()
        proc = subprocess.Popen("exec " + cmd, shell=True, stdout=open(log, "w"), stderr=subprocess.STDOUT,
                                env=dict(os.environ, LD_LIBRARY_PATH=bins[server] + ":" + os.environ.get("LD_LIBRARY_PATH", "")))
        up = False
        while proc.poll() is None and time.time() - t < 900 and not up:
            try: up = call("/health").get("status") == "ok"
            except Exception: time.sleep(3)
        say("RUN", {"run": run, "started": up, "load_s": round(time.time() - t), "why": "" if up else open(log, errors="replace").read()[-900:]})
        if up:
            lid = call("/lora-adapters")[0]["id"]
            def one(p):
                body = {"model": "w", "messages": p["messages"], "max_tokens": p.get("max_tokens") or C["max_tokens"], "temperature": 0.0, "cache_prompt": False, "lora": [{"id": lid, "scale": p.get("lora", 1.0)}],
                        "response_format": {"type": "json_schema", "json_schema": {"name": "draft", "schema": p["schema"], "strict": True}},
                        "chat_template_kwargs": {"enable_thinking": False}}
                t = time.time()
                try: d = call("/v1/chat/completions", body)
                except Exception as exc:
                    if C["parallel"] == 1: raise
                    with lock: out.write(json.dumps({"run": run, "n": n, "prompt": p["run"], "error": repr(exc)[:300]}) + "\n"); out.flush()
                    return
                text = d["choices"][0]["message"].get("content") or ""; m = d.get("timings") or {}
                row = {"run": run, "n": n, "prompt": p["run"], "wall_s": round(time.time() - t, 2), "sha": hashlib.sha256(text.encode()).hexdigest()[:16],
                       "finish": d["choices"][0].get("finish_reason"), "peak_mib": list(peak), "timings": m}
                say("REPLY", {k: row[k] for k in ("run", "wall_s", "sha", "peak_mib")} | {"read": round(m.get("prompt_per_second", 0)), "write": round(m.get("predicted_per_second", 0), 1),
                              "drafted": m.get("draft_n"), "kept": m.get("draft_n_accepted")})
                with lock: out.write(json.dumps(row | {"text": text}, ensure_ascii=False) + "\n"); out.flush()
            prompts, lock = C["prompts"], threading.Lock()
            if C["prompts_file"]:                      # a whole golden split: too large for the job's own source
                found = glob.glob("/kaggle/input/**/" + C["prompts_file"], recursive=True)[0]
                prompts = json.loads(gzip.decompress(open(found, "rb").read()))
            t0 = time.time()
            with ThreadPoolExecutor(C["parallel"]) as pool: list(pool.map(one, prompts))
            say("RUN", {"run": run, "prompts": len(prompts), "parallel": C["parallel"], "took_s": round(time.time() - t0)})
    except Exception as exc:
        say("RUN", {"run": run, "error": repr(exc)[:300], "log": open(log, errors="replace").read()[-600:] if "log" in globals() and log.exists() else ""})
    finally:
        if "proc" in globals() and proc.poll() is None:
            proc.terminate()
            try: proc.wait(60)
            except Exception: proc.kill(); proc.wait()
say("STAGE", "all_done")
'''


def job(prompts: list[dict], runs: list[str], prompts_file: str = "", parallel: int = 1, max_tokens: int = 2000) -> str:
    for r in runs:
        server, sep, way = r.partition(":")
        if server not in ("old", "new") or way not in WAYS:
            raise SystemExit(f"{r!r}: a run is old|new : {' | '.join(WAYS)}")
    # the flags the live launcher serves with (launch_live_qwen4.py, BASE_CMD), so the reference is today's writer
    cmd = (f"@BIN@/llama-server -m @MODEL@ --alias w -ngl 999 --split-mode layer -c {live.CTX} -np {live.SLOTS} -kvu --host 127.0.0.1 --port 8080 "
           "--jinja -ot per_layer_token_embd=CPU --lazy-mode off --load-mode none --chat-template-kwargs '{\"enable_thinking\": false}' "
           "--lora @LORA@ --lora-init-without-apply")
    cfg = dict(runs=runs, prompts_file=prompts_file, parallel=parallel, max_tokens=max_tokens, ways={k: WAYS[k] for k in {r.split(":")[1] for r in runs}}, prompts=[{k: p[k] for k in ("run", "messages", "schema")} for p in prompts],
               cmd=cmd, repo=live.REPO, rev=live.REV, files=live.FILES, lora=live.LORA_FILE, lora_sha=live.LORA_SHA256,
               kept_file=live.KEPT_FILE, kept_sha=live.KEPT_SHA256, tag=NEW_TAG, new=NEW)
    return JOB.replace("@CONFIG@", base64.b64encode(zlib.compress(json.dumps(cfg, ensure_ascii=False).encode(), 9)).decode())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kernel", required=True)
    ap.add_argument("--prompts", type=Path, help='[{"run", "messages", "schema"}]')
    ap.add_argument("--prompts-dataset", help="in place of --prompts: a private dataset of the account that holds prompts.bin, the same list gzipped (a prompt may carry its own max_tokens and lora scale: 400 and 0 for the judge) (Kaggle unpacks a .gz)")
    ap.add_argument("--parallel", type=int, default=1, help="requests in flight (the live writer has four slots)")
    ap.add_argument("--max-tokens", type=int, default=2000)
    ap.add_argument("--runs", required=True)
    ap.add_argument("--build", type=Path, required=True, help="a folder outside the repository")
    ap.add_argument("--timeout-seconds", type=int, default=3 * 3600)
    ap.add_argument("--launch", action="store_true")
    a = ap.parse_args()
    if bool(a.prompts) == bool(a.prompts_dataset):
        ap.error("one of --prompts and --prompts-dataset is needed")
    source = job(json.loads(a.prompts.read_text(encoding="utf-8")) if a.prompts else [], a.runs.split(","),
                 "prompts.bin" if a.prompts_dataset else "", a.parallel, a.max_tokens)
    compile(source, "run_job.py", "exec")
    a.build.mkdir(parents=True, exist_ok=True)
    (a.build / "run_job.py").write_text(source, encoding="utf-8")
    user = a.kernel.split("/", 1)[0]
    (a.build / "kernel-metadata.json").write_text(json.dumps({
        "id": a.kernel, "title": a.kernel.rsplit("/", 1)[-1], "code_file": "run_job.py", "language": "python", "kernel_type": "script",
        "is_private": True, "enable_gpu": True, "enable_internet": True, "competition_sources": [], "kernel_sources": [], "model_sources": [],
        "dataset_sources": [f"{user}/{live.LORA_DATASET}"] + ([f"{user}/{live.KEPT_DATASET}"] if "old:" in a.runs else [])
        + ([a.prompts_dataset] if a.prompts_dataset else [])}, indent=2), encoding="utf-8")
    print(f"job written: {a.build} ({len(source) // 1024} KB)")
    if a.launch:
        print(live.kaggle("kernels", "push", "-p", str(a.build), "-t", str(a.timeout_seconds), "--accelerator", "NvidiaTeslaT4").strip())


if __name__ == "__main__":
    main()
