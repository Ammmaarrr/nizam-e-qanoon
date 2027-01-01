"""Inside the AMD machine's container (D-443): the four model services on one MI300X, with the NVIDIA setup's models and flags.

    run.py fetch                 the models at their pinned revisions, into /models
    run.py check                 is this card an MI300X, and does 4-bit work on it?
    run.py serve --hours 3       start all four and wait; they stop at the time limit, at /run-nq/stop, or when one fails

The writer 8000 (llama-server behind it on 8080), search 8090, speech 8091. All listen on the machine's own loopback only: the
laptop reaches them through SSH, so nothing is open to the internet. STOPPING THE SERVICES DOES NOT STOP THE BILL: the machine
is charged until it is destroyed in the provider's console.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# the NVIDIA setup's pins (tools/modal/live_l40s.py); tests/test_amd_setup.py fails if the two ever differ
REPO, REV = "ggml-org/Qwen4-35B-A3B-GGUF", "06c1bf24df22f0045948928730f4ac8169a81f30"
FILES = [f"Qwen4-35B-A3B-Q4_K_M-0000{i}-of-00003.gguf" for i in (1, 2, 3)]
ALIAS = "qwen4-35b-a3b-q4km"
CTX, SLOTS = 98304, 4
CACHE_RAM_MIB = 0
LORA_FILE = "writer-lora-assembly6-step198.gguf"
LORA_SHA256 = "25e15a176a4a3a836480c2bd4682694fa11b776027e1f07bc8cb7b2dc61647f2"
ENCODER = ("Qwen/Qwen3-Embedding-8B", "1d8ad4ca9b3dd8059ad90a75d4983776a23d44af")
RERANKER = ("Qwen/Qwen3-Reranker-8B", "77d193c791ed757ca307ee72715aa132723da912")
SPEECH = "large-v3-turbo"
# CTranslate2 does not list the MI300X among its AMD cards, so speech runs on the machine's processor, in 8 bits
SPEECH_COMPUTE = "int8_float32"
CARD = "gfx942"

SVC, MODELS, RUN = Path("/opt/svc"), Path("/models"), Path("/run-nq")


def llama_command(gguf: str, lora: str) -> list[str]:
    return ["/opt/llama.cpp/build/bin/llama-server", "-m", gguf, "--alias", ALIAS, "-ngl", "999", "--split-mode", "layer",
            "-c", str(CTX), "-np", str(SLOTS), "-kvu", "--host", "127.0.0.1", "--port", "8080", "--jinja",
            "-ot", "per_layer_token_embd=CPU", "--cache-ram", str(CACHE_RAM_MIB), "--lazy-mode", "off", "--load-mode", "none",
            "--chat-template-kwargs", '{"enable_thinking": false}', "--lora", lora, "--lora-init-without-apply"]


def services(gguf: str, lora: str, digests: dict, streams: bool = True) -> list[dict]:
    """what is started, in order: its command, its own settings, and the address and answer that say it is ready"""
    py = sys.executable
    return [
        dict(name="llama", cmd=llama_command(gguf, lora), env={}, url="http://127.0.0.1:8080/health", ready=200, limit=40 * 60),
        dict(name="writer", cmd=[py, "-m", "uvicorn", "serve_qwen4:app", "--host", "127.0.0.1", "--port", "8000"],
             env=dict(NQ_KAGGLE_TUNNEL_TOKEN_SHA256=digests["writer"], NQ_SLOTS=str(SLOTS), NQ_CTX_TOKENS=str(CTX), NQ_LLAMA_ALIAS=ALIAS,
                      NQ_KAGGLE_MODEL="Qwen/Qwen4-35B-A3B", NQ_GGUF_REVISION=REV, NQ_LLAMA_LOG=str(RUN / "llama.log"), NQ_HOST="AMD"),
             url="http://127.0.0.1:8000/ready", ready=401, limit=10 * 60),
        dict(name="search", cmd=[py, "-m", "nizam.inference.gpu_service", "--host", "127.0.0.1", "--port", "8090"],
             env=dict(PYTHONPATH=str(SVC), NIZAM_GPU_SERVICE_TOKEN_SHA256=digests["search"],
                      NIZAM_GPU_SERVICE_ENCODER_DIR=str(SVC / "models/encoder-gpu-nf4"),
                      NIZAM_GPU_SERVICE_RERANKER_DIR=str(SVC / "models/reranker-gpu-nf4"),
                      NIZAM_GPU_SERVICE_ENCODER_DEVICE="0", NIZAM_GPU_SERVICE_RERANKER_DEVICE="0", NIZAM_GPU_SERVICE_RERANKER_SECOND_DEVICE="0",
                      NIZAM_GPU_SERVICE_STREAMS="on" if streams else "off"),
             url="http://127.0.0.1:8090/health", ready=401, limit=40 * 60),
        dict(name="speech", cmd=[py, str(SVC / "speech_server.py"), "--model", SPEECH, "--port", "8091", "--device", "cpu",
                                 "--compute-type", SPEECH_COMPUTE],
             env=dict(NQ_SPEECH_TOKEN_SHA256=digests["speech"]), url="http://127.0.0.1:8091/health", ready=401, limit=15 * 60),
    ]


def say(stage: str, **more) -> None:
    row = json.dumps(dict(at=time.strftime("%H:%M:%S"), stage=stage, **more))
    print("NQ_AMD " + row, flush=True)
    if RUN.is_dir():
        with open(RUN / "events.jsonl", "a", encoding="utf-8") as fh:
            fh.write(row + "\n")


def checked_adapter(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    if h.hexdigest() != LORA_SHA256:
        raise SystemExit(f"{path.name} is not the shipped adapter (sha256 {h.hexdigest()})")
    return str(path)


def fetch() -> None:
    from faster_whisper import download_model
    from huggingface_hub import hf_hub_download, snapshot_download
    for f in FILES:
        hf_hub_download(REPO, f, revision=REV, local_dir=str(MODELS / "writer"))
    for name, rev in (ENCODER, RERANKER):
        snapshot_download(name, revision=rev, allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model", "*.tiktoken"])
    download_model(SPEECH)
    say("models_fetched")


def nf4_error(torch, bnb, n: int = 512) -> float:
    """how far a 4-bit layer is from the exact product. NF4 keeps about a tenth; a card that decodes it wrongly is far off"""
    torch.manual_seed(0)
    w, x = torch.randn(n, n), torch.randn(16, n)
    layer = bnb.nn.Linear4bit(n, n, bias=False, compute_dtype=torch.float16, compress_statistics=True, quant_type="nf4")
    layer.weight = bnb.nn.Params4bit(w.clone(), requires_grad=False, quant_type="nf4", compress_statistics=True)
    layer = layer.cuda()
    got, want = layer(x.half().cuda()).float().cpu(), x @ w.T
    return float((got - want).norm() / want.norm())


def check_card() -> None:
    import torch
    if not torch.version.hip or not torch.cuda.is_available():
        raise SystemExit("PyTorch sees no AMD card here (are /dev/kfd and /dev/dri passed in?)")
    info = subprocess.run(["rocminfo"], capture_output=True, text=True).stdout
    if CARD not in info:
        raise SystemExit(f"this card is not {CARD} (MI300X); the image is built for that card only")
    import bitsandbytes as bnb
    err = nf4_error(torch, bnb)
    say("card_checked", card=torch.cuda.get_device_name(0), rocm=torch.version.hip, torch=torch.__version__, bitsandbytes=bnb.__version__,
        memory_gib=round(torch.cuda.get_device_properties(0).total_memory / 2**30), nf4_error=round(err, 3))
    if not err < 0.2:
        raise SystemExit(f"4-bit arithmetic is wrong on this card (error {err:.2f}); search would be wrong, so nothing starts")


def used_mib() -> dict:
    gpu = 0
    for f in glob.glob("/sys/class/drm/card*/device/mem_info_vram_used"):
        try:
            gpu += int(Path(f).read_text()) >> 20
        except OSError:
            pass
    mem = {k: int(v.split()[0]) >> 10 for k, _, v in (x.partition(":") for x in open("/proc/meminfo")) if v.strip()}
    return {"gpu_mib": gpu, "host_mib": mem["MemTotal"] - mem["MemAvailable"]}


def answers(url: str, code: int, opened=urllib.request.urlopen) -> bool:
    try:
        with opened(url, timeout=3) as r:
            return r.status == code
    except urllib.error.HTTPError as e:
        return e.code == code
    except Exception:  # noqa: BLE001 -- not up yet
        return False


def supervise(wanted: list[dict], hours: float, run: Path, up=answers, tick: float = 5.0, memory=used_mib) -> str:
    """start each service once the one before it answers; return why it ended. Every process it started is stopped with it."""
    stop, procs, peak = run / "stop", [], {}
    stop.unlink(missing_ok=True)
    end = time.time() + hours * 3600

    def over() -> str | None:
        dead = next((s["name"] for s, p in procs if p.poll() is not None), None)
        return f"{dead} exited" if dead else "stop file" if stop.exists() else "time limit" if time.time() >= end else None
    try:
        for s in wanted:
            log = open(run / f"{s['name']}.log", "ab")
            procs.append((s, subprocess.Popen(s["cmd"], env=dict(os.environ, **s["env"]), stdout=log, stderr=subprocess.STDOUT,
                                              cwd=SVC if SVC.is_dir() else None)))
            limit = time.time() + s["limit"]
            while not up(s["url"], s["ready"]):
                if why := over():
                    return why
                if time.time() > limit:
                    return f"{s['name']} was not ready in time"
                time.sleep(tick)
            say(f"{s['name']}_ready", **memory())
        say("serving", hours=hours)
        while not (why := over()):
            now = memory()
            if any(v > peak.get(k, 0) for k, v in now.items()):
                peak = {k: max(v, peak.get(k, 0)) for k, v in now.items()}
                (run / "peak.json").write_text(json.dumps(peak))
            time.sleep(tick)
        return why
    finally:
        for _, p in reversed(procs):
            p.terminate()
        for _, p in reversed(procs):
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                p.kill()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("fetch", "check", "serve"))
    ap.add_argument("--hours", type=float, default=3.0)
    ap.add_argument("--one-stream", action="store_true", help="if the card refuses the search models' separate streams")
    a = ap.parse_args()
    if a.what == "fetch":
        return fetch()
    check_card()
    if a.what == "serve":
        digests = {k: os.environ[f"NQ_{k.upper()}_SHA256"] for k in ("writer", "search", "speech")}
        why = supervise(services(str(MODELS / "writer" / FILES[0]), checked_adapter(MODELS / LORA_FILE), digests, not a.one_stream), a.hours, RUN)
        say("stopped", why=why, note="the machine is still being charged until it is destroyed")
        if why not in ("time limit", "stop file"):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
