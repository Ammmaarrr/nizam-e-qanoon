"""The whole live GPU side on one Modal L40S (48 GB), for the end-to-end test of 24 Dec 2026 (D-418).

What ran on two Kaggle 2xT4 sessions runs here in one container, with the same models, revisions and flags:
  - the writer: llama.cpp at the pinned commit (built for the L40S, sm_89), ggml-org Qwen4-35B-A3B Q4_K_M at its pinned
    revision, the shipped LoRA loaded unapplied (sha256 checked), 4 slots on one 98,304-token pool (D-424), thinking off, the
    per-layer token embeddings in host RAM (D-397), behind serve_qwen4.py (the courtroom's and the writer's contract);
  - the GPU retrieval service (nizam/inference/gpu_service.py): Qwen3-Embedding-8B and Qwen3-Reranker-8B, NF4 (D-182),
    on the same card; the judgment search's second lane runs on the reranker's own weights (D-420: on one card a second
    copy bought no compute and cost ~4.8 GB; D-388's copy stays where it has a card of its own). --memory-gib caps
    what the retrieval process may hold (default 19 GiB, D-424; 21 before), so it can never take the writer's memory
    (D-420, D-418 F7): with a 65,536 pool the writer held a fixed 22,665 MiB, retrieval's worst case (tools/modal/stress_memory.py) reserved 18.26 GiB and
    the card peaked at 42,073 of 46,068 MiB; under the cap the worst case answered 200 throughout.
Each is reachable at its own Modal URL with a bearer token whose SHA-256 alone is passed in; the tokens stay in
~/.nq/modal_live.json outside the repository. GPU memory is sampled every 15 s to the Volume (gpu_mem.csv). The per
process sample (gpu_proc.csv) is kept but cannot tell the two apart: inside the container nvidia-smi gives every
process the same name and the card's total (25 Dec 2026); the writer's share is read at load (writer_loaded).

The container stops itself at --hours (hard limit, default 3) or when `stop` below sets the stop signal (D-419);
`modal app stop nizam-live` stops it at once. Nothing is left running.

  modal run tools/modal/live_l40s.py::prefetch           # CPU only: models into the Volume (once)
  modal volume put nizam-live <adapter.gguf> /lora/      # the writer's adapter (once)
  python tools/modal/live_l40s.py tokens                 # new tokens -> ~/.nq/modal_live.json
  modal run --detach tools/modal/live_l40s.py::serve --writer-sha ... --gpu-sha ... --hours 3
  modal run tools/modal/live_l40s.py::stop
  modal run tools/modal/live_l40s.py::prove_24gb --bodies REQUESTS.json --out RESULT.json   # the writer alone on 24 GB
"""
from __future__ import annotations

import json
import pathlib
import sys

import modal

_HERE = pathlib.Path(__file__).resolve()
# the repository on the laptop; in the container the script sits alone at /root (nothing below reads ROOT there)
ROOT = _HERE.parents[2] if len(_HERE.parents) > 2 else _HERE.parent
LIVE = ROOT / "ml" / "courtroom_corpus" / "kaggle" / "live_backend"

# the same pins as the Kaggle sessions (launch_live_qwen4.py, models/*-gpu-nf4)
LLAMA_CPP = "8b8de44c287ae2390adbb7a6d7e251f514602c43"
REPO, REV = "ggml-org/Qwen4-35B-A3B-GGUF", "06c1bf24df22f0045948928730f4ac8169a81f30"
FILES = [f"Qwen4-35B-A3B-Q4_K_M-0000{i}-of-00003.gguf" for i in (1, 2, 3)]
ALIAS = "qwen4-35b-a3b-q4km"
# D-424: 98,304 shared by four slots. A recorded writer request is 18,638 tokens at the median and 27,027 at most, and
# the proxy makes a request wait until it fits (D-423), so a smaller pool costs a wait, never a failed answer. Each
# 65,536 tokens hold ~1.9 GB of the card
CTX, SLOTS = 98304, 4
CACHE_RAM_MIB = 0            # D-424, D-426: the prompt cache took 8 GiB of host memory; it reused short prompts only, ~0.45 s each
LORA_FILE = "writer-lora-assembly6-step198.gguf"
LORA_SHA256 = "25e15a176a4a3a836480c2bd4682694fa11b776027e1f07bc8cb7b2dc61647f2"
ENCODER = ("Qwen/Qwen3-Embedding-8B", "1d8ad4ca9b3dd8059ad90a75d4983776a23d44af")
RERANKER = ("Qwen/Qwen3-Reranker-8B", "77d193c791ed757ca307ee72715aa132723da912")
GPU, CPU, MEMORY_MIB = "L40S", 8, 24 * 1024   # D-424: 28.0 GiB measured with the 8 GiB prompt cache, now off
# Modal's list prices read 24 Dec 2026 (modal.com/pricing): L40S $0.000553/s, $0.0000131 a core-second,
# $0.00000222 a GiB-second
RATE_PER_S = 0.000553 + CPU * 0.0000131 + (MEMORY_MIB / 1024) * 0.00000222

app = modal.App("nizam-live")
vol = modal.Volume.from_name("nizam-live", create_if_missing=True)
# D-419: the stop signal. A running container does not see a file another container writes to the Volume until it
# reloads the Volume, and the serving loop never did, so the stop file was missed on 24 Dec (D-418 F9);
# a Dict is read live.
control = modal.Dict.from_name("nizam-live-control", create_if_missing=True)

image = (
    modal.Image.from_registry("nvidia/cuda:12.4.1-devel-ubuntu22.04", add_python="3.12")
    .apt_install("git", "cmake", "build-essential", "wget")
    .run_commands(
        f"git clone -q https://github.com/ggml-org/llama.cpp /opt/llama.cpp && git -C /opt/llama.cpp checkout -q {LLAMA_CPP}",
        # as on Kaggle: the legacy CUDA pool (D-396 measured VMM: no effect), linked against the toolkit's stubs
        "cd /opt/llama.cpp && cmake -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=89 -DGGML_CUDA_NO_VMM=ON "
        "-DLLAMA_CURL=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_LIBRARY_PATH=/usr/local/cuda/lib64/stubs > /dev/null "
        "&& cmake --build build -j 8 --target llama-server > /dev/null",
    )
    .pip_install("torch==2.6.0", "transformers==4.51.3", "accelerate==1.6.0", "bitsandbytes", "fastapi", "uvicorn",
                 "pydantic>=2", "huggingface_hub>=0.25", "numpy")
    # D-423: a second way in, as on Kaggle, for when Modal's own tunnel resets connections (27 Dec)
    .run_commands("wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 "
                  "-O /usr/local/bin/cloudflared && chmod +x /usr/local/bin/cloudflared")
    .env({"HF_HOME": "/vol/hf", "PYTHONIOENCODING": "utf-8"})
    .add_local_file(LIVE / "serve_qwen4.py", "/opt/svc/serve_qwen4.py")
    .add_local_file(ROOT / "nizam" / "inference" / "gpu_service.py", "/opt/svc/nizam/inference/gpu_service.py")
    .add_local_file(pathlib.Path("/mnt/e/nizam-data/models/encoder-gpu-nf4/encoder.json")
                    if pathlib.Path("/mnt/e/nizam-data").exists() else pathlib.Path("E:/nizam-data/models/encoder-gpu-nf4/encoder.json"),
                    "/opt/svc/models/encoder-gpu-nf4/encoder.json")
    .add_local_file(pathlib.Path("/mnt/e/nizam-data/models/reranker-gpu-nf4/reranker.json")
                    if pathlib.Path("/mnt/e/nizam-data").exists() else pathlib.Path("E:/nizam-data/models/reranker-gpu-nf4/reranker.json"),
                    "/opt/svc/models/reranker-gpu-nf4/reranker.json")
)


@app.function(image=image, cpu=4, memory=8 * 1024, volumes={"/vol": vol}, timeout=2 * 3600)
def prefetch() -> dict:
    """CPU only (cheap): the writer's GGUF and both 8B models into the Volume, at their pinned revisions"""
    import time
    from huggingface_hub import hf_hub_download, snapshot_download
    t0, got = time.time(), {}
    for f in FILES:
        got[f] = hf_hub_download(REPO, f, revision=REV, local_dir="/vol/model")
    for name, rev in (ENCODER, RERANKER):
        got[name] = snapshot_download(name, revision=rev, allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model",
                                                                            "*.tiktoken", "merges.txt", "vocab.json"])
    vol.commit()
    return {"seconds": round(time.time() - t0), "files": got}


def _quick_tunnel(port: int, limit_s: int = 40):
    """D-423: a Cloudflare quick tunnel to `port` -> (process, url); url is None if none came within the limit"""
    import re
    import subprocess
    import time
    log = pathlib.Path(f"/tmp/cloudflared-{port}.log")
    p = subprocess.Popen(["cloudflared", "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
                         stdout=log.open("w"), stderr=subprocess.STDOUT)
    end = time.time() + limit_s
    while time.time() < end and p.poll() is None:
        found = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", log.read_text(errors="replace"))
        if found:
            return p, found.group(0)
        time.sleep(0.5)
    return p, None


def _sh(cmd: str) -> str:
    import subprocess
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return (r.stdout or "") + (r.stderr or "")


def _wait(url: str, ok_codes: tuple, limit_s: int, proc, what: str) -> None:
    import time
    import urllib.error
    import urllib.request
    end = time.time() + limit_s
    while True:
        if proc.poll() is not None:
            raise RuntimeError(f"{what} exited before it was ready")
        try:
            urllib.request.urlopen(url, timeout=3)
            if 200 in ok_codes:
                return
        except urllib.error.HTTPError as e:
            if e.code in ok_codes:
                return
        except Exception:                                        # noqa: BLE001
            pass
        if time.time() > end:
            raise TimeoutError(f"{what} not ready in {limit_s} s")
        time.sleep(5)


@app.function(image=image, gpu=GPU, cpu=CPU, memory=MEMORY_MIB, volumes={"/vol": vol}, timeout=6 * 3600)
def serve(writer_sha: str, gpu_sha: str, hours: float = 3.0, second_reranker: bool = True,
          memory_gib: float = 19.0) -> dict:
    import datetime as dt
    import glob
    import hashlib
    import os
    import subprocess
    import threading
    import time

    t_start = time.time()
    live = pathlib.Path("/vol/live")
    live.mkdir(parents=True, exist_ok=True)
    (live / "stop").unlink(missing_ok=True)
    control["stop"] = False
    log = open(live / "events.jsonl", "a", encoding="utf-8")

    def event(stage: str, **kw):
        row = dict(t=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), s=round(time.time() - t_start), stage=stage, **kw)
        log.write(json.dumps(row) + "\n")
        log.flush()
        print("NQ_LIVE " + json.dumps(row), flush=True)
        vol.commit()

    event("container_up", gpu=_sh("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader").strip(),
          rate_per_hour=round(RATE_PER_S * 3600, 3))

    # GPU memory every 15 s, the whole session (the measurement this run is for)
    def sample():
        with open(live / "gpu_mem.csv", "a", encoding="utf-8") as f:
            while True:
                f.write(f"{round(time.time() - t_start)},"
                        + _sh("nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu --format=csv,noheader,nounits").strip() + "\n")
                f.flush()
                time.sleep(15)
    threading.Thread(target=sample, daemon=True).start()

    # D-420: every 2 s, each process's own GPU memory (llama-server against the retrieval service's python)
    def sample_proc():
        with open(live / "gpu_proc.csv", "a", encoding="utf-8") as f:
            while True:
                rows = _sh("nvidia-smi --query-compute-apps=process_name,used_memory --format=csv,noheader,nounits")
                t = round(time.time() - t_start)
                for line in rows.strip().splitlines():
                    f.write(f"{t},{line.strip()}\n")
                f.flush()
                time.sleep(2)
    threading.Thread(target=sample_proc, daemon=True).start()

    # D-423: host memory every 5 s (never measured before: D-418 sampled the GPU only). Modal bills the higher of the
    # request and the use (modal.com/docs/guide/resources), so the request can only be cut from a measured peak:
    # the container's cgroup (all of it, and the anonymous part that cannot be dropped, against the page cache that
    # can), the writer's and the retrieval service's own resident memory, and what the kernel says is available
    def _cg(name):
        for base in ("/sys/fs/cgroup", "/sys/fs/cgroup/memory"):
            try:
                return open(f"{base}/{name}").read().strip()
            except OSError:
                continue
        return ""

    def _rss(word):
        kb = 0
        for d in glob.glob("/proc/[0-9]*"):
            try:
                if word in open(f"{d}/cmdline", "rb").read().decode(errors="ignore"):
                    kb += next(int(x.split()[1]) for x in open(f"{d}/status") if x.startswith("VmRSS:"))
            except (OSError, StopIteration, ValueError):
                continue
        return kb // 1024

    def sample_host():
        with open(live / "host_mem.csv", "a", encoding="utf-8") as f:
            f.write("t,cgroup_mib,anon_mib,file_mib,writer_rss_mib,retrieval_rss_mib,available_mib\n")
            while True:
                st = dict(x.split() for x in _cg("memory.stat").splitlines() if len(x.split()) == 2)
                cur = _cg("memory.current") or _cg("memory.usage_in_bytes") or "0"
                avail = next((int(x.split()[1]) // 1024 for x in open("/proc/meminfo") if x.startswith("MemAvailable")), 0)
                f.write(f"{round(time.time() - t_start)},{int(cur) >> 20},{int(st.get('anon', st.get('rss', 0))) >> 20},"
                        f"{int(st.get('file', st.get('cache', 0))) >> 20},{_rss('llama-server')},{_rss('gpu_service')},"
                        f"{avail}\n")
                f.flush()
                time.sleep(5)
    threading.Thread(target=sample_host, daemon=True).start()

    # the writer's adapter, its sha256 checked before the server starts (D-346)
    lora = sorted(glob.glob(f"/vol/lora/**/{LORA_FILE}", recursive=True))
    if not lora:
        raise RuntimeError(f"{LORA_FILE} is not on the Volume (/lora)")
    h = hashlib.sha256()
    with open(lora[0], "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    if h.hexdigest() != LORA_SHA256:
        raise RuntimeError("the writer's adapter has the wrong sha256")
    event("writer_adapter_checked")

    gguf = f"/vol/model/{FILES[0]}"
    llama = subprocess.Popen(
        f"exec /opt/llama.cpp/build/bin/llama-server -m {gguf} --alias {ALIAS} -ngl 999 --split-mode layer "
        f"-c {CTX} -np {SLOTS} -kvu --host 127.0.0.1 --port 8080 --jinja -ot per_layer_token_embd=CPU "
        f"--cache-ram {CACHE_RAM_MIB} --lazy-mode off --load-mode none --chat-template-kwargs '{{\"enable_thinking\": false}}' "
        f"--lora {lora[0]} --lora-init-without-apply > /vol/live/llama.log 2>&1", shell=True)
    _wait("http://127.0.0.1:8080/health", (200,), 40 * 60, llama, "llama-server")
    event("writer_loaded", gpu_mem=_sh("nvidia-smi --query-gpu=memory.used --format=csv,noheader").strip())

    proxy_env = dict(os.environ, NQ_KAGGLE_TUNNEL_TOKEN_SHA256=writer_sha, NQ_SLOTS=str(SLOTS), NQ_CTX_TOKENS=str(CTX), NQ_LLAMA_ALIAS=ALIAS,
                     NQ_KAGGLE_MODEL="Qwen/Qwen4-35B-A3B", NQ_GGUF_REVISION=REV, NQ_LLAMA_LOG="/vol/live/llama.log",
                     NQ_HOST="Modal")
    # Modal's tunnel reaches the container's own address, not its loopback: both services listen on 0.0.0.0 (each still
    # refuses any request without its bearer token)
    proxy = subprocess.Popen(["python", "-m", "uvicorn", "serve_qwen4:app", "--host", "0.0.0.0", "--port", "8000"],
                             env=proxy_env, cwd="/opt/svc")

    gpu_env = dict(os.environ, PYTHONPATH="/opt/svc", NIZAM_GPU_SERVICE_TOKEN_SHA256=gpu_sha,
                   NIZAM_GPU_SERVICE_ENCODER_DIR="/opt/svc/models/encoder-gpu-nf4",
                   NIZAM_GPU_SERVICE_RERANKER_DIR="/opt/svc/models/reranker-gpu-nf4",
                   NIZAM_GPU_SERVICE_ENCODER_DEVICE="0", NIZAM_GPU_SERVICE_RERANKER_DEVICE="0",
                   NIZAM_GPU_SERVICE_RERANKER_SECOND_DEVICE="0" if second_reranker else "",
                   PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True",
                   NIZAM_GPU_SERVICE_MEMORY_GIB=str(memory_gib) if memory_gib else "")
    for d in ("/opt/svc/nizam", "/opt/svc/nizam/inference"):
        pathlib.Path(d, "__init__.py").touch()
    retrieval = subprocess.Popen(["python", "-m", "nizam.inference.gpu_service", "--host", "0.0.0.0", "--port", "8090"],
                                 env=gpu_env, cwd="/opt/svc", stdout=open("/vol/live/gpu_service.log", "a"),
                                 stderr=subprocess.STDOUT)
    _wait("http://127.0.0.1:8000/ready", (401,), 10 * 60, proxy, "the writer's proxy")
    _wait("http://127.0.0.1:8090/health", (401,), 40 * 60, retrieval, "the GPU retrieval service")
    svc_log = open("/vol/live/gpu_service.log", encoding="utf-8", errors="replace").read()
    second_loaded = "second_reranker_not_loaded" not in svc_log
    event("retrieval_loaded", second_reranker=second_reranker and second_loaded,
          second_lane="shared weights" if "second_reranker_lane shared" in svc_log else "copy",
          memory_gib=memory_gib or None,
          gpu_mem=_sh("nvidia-smi --query-gpu=memory.used --format=csv,noheader").strip())

    with modal.forward(8000) as w, modal.forward(8090) as g:
        (cfw, w2), (cfg, g2) = _quick_tunnel(8000), _quick_tunnel(8090)
        (live / "urls.json").write_text(json.dumps({"writer": w.url, "gpu": g.url, "writer_cf": w2, "gpu_cf": g2}))
        event("serving", writer=w.url, gpu=g.url, writer_cf=w2, gpu_cf=g2)
        end = t_start + hours * 3600
        why = "hours"
        while time.time() < end:
            if control.get("stop", False):
                why = "stop signal"
                break
            if llama.poll() is not None or proxy.poll() is not None or retrieval.poll() is not None:
                why = "a process exited"
                break
            time.sleep(10)
    for p in (cfw, cfg, retrieval, proxy, llama):
        p.terminate()
    seconds = round(time.time() - t_start)
    event("stopped", why=why, seconds=seconds, cost_usd=round(seconds * RATE_PER_S, 2),
          host_peak_mib=int(_cg("memory.peak") or _cg("memory.max_usage_in_bytes") or 0) >> 20)   # D-423
    return {"why": why, "seconds": seconds, "cost_usd": round(seconds * RATE_PER_S, 2)}


@app.function(image=image, gpu="L4", cpu=4, memory=20 * 1024, volumes={"/vol": vol}, timeout=480)
def writer_24gb(cases: list, contexts: list) -> dict:
    """D-424: does the writer fit a 24 GB card? The writer alone, the live flags, real long requests at once; the first
    context that serves every request is the answer. Memory every 0.5 s; the function ends by itself (480 s at most)."""
    import subprocess
    import threading
    import time
    import urllib.request
    from concurrent.futures import ThreadPoolExecutor
    t0, out = time.time(), dict(gpu=_sh("nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv,noheader").strip(),
                                runs=[])
    used = lambda: int(_sh("nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits").strip())   # noqa: E731

    def ask(case):
        t = time.time()
        req = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions", data=json.dumps(case["body"]).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            r = json.loads(urllib.request.urlopen(req, timeout=300).read())
        except urllib.error.HTTPError as e:
            return dict(error=f"{e.code} {e.read()[:300]!r}")
        text, tm = r["choices"][0]["message"]["content"], r.get("timings", {})
        try:
            valid = isinstance(json.loads(text), dict)
        except ValueError:
            valid = False
        return dict(s=round(time.time() - t, 1), prompt=r["usage"]["prompt_tokens"], reply=r["usage"]["completion_tokens"],
                    read_tps=round(tm.get("prompt_per_second", 0)), write_tps=round(tm.get("predicted_per_second", 0), 1),
                    finish=r["choices"][0]["finish_reason"], valid_json=valid, same_as_live=text == case["stored"])

    for ctx in contexts:
        run = dict(ctx=ctx)
        out["runs"].append(run)
        p = subprocess.Popen(
            f"exec /opt/llama.cpp/build/bin/llama-server -m /vol/model/{FILES[0]} --alias {ALIAS} -ngl 999 "
            f"-c {ctx} -np {SLOTS} -kvu --host 127.0.0.1 --port 8080 --jinja -ot per_layer_token_embd=CPU --lazy-mode off "
            f"--cache-ram {CACHE_RAM_MIB} "
            f"--load-mode none --chat-template-kwargs '{{\"enable_thinking\": false}}' "
            f"--lora $(ls /vol/lora/{LORA_FILE} /vol/lora/*/{LORA_FILE} 2>/dev/null | head -1) --lora-init-without-apply "
            f"> /tmp/llama.log 2>&1", shell=True)
        try:
            _wait("http://127.0.0.1:8080/health", (200,), 240, p, "llama-server")
        except Exception as e:                                   # noqa: BLE001
            run.update(served=False, why=str(e), log=_sh("grep -iE 'error|memory|fail' /tmp/llama.log | tail -6"))
            p.kill()
            p.wait()
            continue
        run.update(load_s=round(time.time() - t0), loaded_mib=used())
        peak, going = [run["loaded_mib"]], [True]

        def watch():
            while going[0]:
                peak.append(used())
                time.sleep(0.5)
        w = threading.Thread(target=watch, daemon=True)
        w.start()
        t = time.time()
        with ThreadPoolExecutor(3) as ex:                         # three at once: what 65,536 tokens hold at the median
            run["three_at_once"] = list(ex.map(ask, cases[:3]))
        run["three_wall_s"] = round(time.time() - t, 1)
        run["one_alone"] = ask(cases[3])
        going[0] = False
        w.join()
        run.update(peak_mib=max(peak), host_rss_mib=int(_sh("ps -o rss= -C llama-server").split()[0]) // 1024)
        run["served"] = all("error" not in x for x in run["three_at_once"] + [run["one_alone"]])
        p.terminate()
        p.wait()
        if run["served"]:
            break
    out.update(seconds=round(time.time() - t0),
               cost_usd=round((time.time() - t0) * (0.000206 + 4 * 0.0000131 + 20 * 0.00000222), 3))
    return out


@app.local_entrypoint()
def prove_24gb(bodies: str, out: str, contexts: str = "65536,49152"):
    r = writer_24gb.remote(json.loads(pathlib.Path(bodies).read_text()), [int(x) for x in contexts.split(",")])
    pathlib.Path(out).write_text(json.dumps(r, indent=1))
    print(json.dumps(r, indent=1))


@app.function(image=modal.Image.debian_slim(), volumes={"/vol": vol}, timeout=120)
def stop() -> str:
    control["stop"] = True
    return "stop signal set; the session ends within 10 s"


if __name__ == "__main__" and sys.argv[1:] == ["tokens"]:
    import hashlib
    import secrets
    conn = pathlib.Path.home() / ".nq" / "modal_live.json"
    if str(conn.resolve()).startswith(str(ROOT.resolve())):
        raise SystemExit("the token file must be outside the repository")
    conn.parent.mkdir(parents=True, exist_ok=True)
    tok = {"writer": secrets.token_urlsafe(32), "gpu": secrets.token_urlsafe(32)}
    conn.write_text(json.dumps(tok))
    conn.chmod(0o600)
    print(json.dumps({k: hashlib.sha256(v.encode()).hexdigest() for k, v in tok.items()}))
