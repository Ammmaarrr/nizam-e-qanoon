"""Launch the courtroom's speech recogniser on a Kaggle GPU (D-431): counsel speaks Urdu, English or both.

    python launch_speech.py --kernel <user>/nq-speech --connection-file ~/.nq/speech.json --launch

One self-contained private kernel (no dataset): it holds simulation/service/app/speech_server.py whole, loads the model in
faster-whisper on one card, serves it on 127.0.0.1:8091 behind a bearer check (only the token's digest is in Kaggle's
stored source; the token is in the connection file, outside the repository) and opens a Cloudflare quick tunnel, printing
NQ_SPEECH_TUNNEL=<url>. The model is served in 8 bits, the server's own default (D-442); one kept in the transformers format is
converted first. Recordings are never stored.

With --voice (D-454) the session also writes the court's live voice: the account's private datasets nq-llama-server (the kept
llama.cpp build, D-451) and nq-mio-voice (Indic-Mio) are attached, and the model runs on the second card behind the same
token. If it cannot start, the recogniser is served without it and NQ_VOICE says why.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "ml" / "courtroom_corpus" / "kaggle"))
SERVER = ROOT / "simulation" / "service" / "app" / "speech_server.py"
MODEL = "large-v3-turbo"
VOICE_DATASET, VOICE_FILE = "nq-mio-voice", "indic-mio-q4_k_m.gguf.bin"
VOICE_SHA256 = "34eafe8c98ac5415aa8354bc28d01265ec5b203b4b327a05a543d9d889ef7dc4"

JOB = r'''
import glob, os, pathlib, re, site, subprocess, sys, threading, time, traceback, urllib.request, urllib.error
print("NQ_STAGE=installing", flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "faster-whisper", "nvidia-cublas-cu12", "nvidia-cudnn-cu12==9.*",
                "fastapi", "uvicorn"], check=True)
subprocess.run("wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 "
               "-O /tmp/cloudflared && chmod +x /tmp/cloudflared", shell=True, check=True)
root = pathlib.Path("/tmp/speech"); root.mkdir(exist_ok=True)
(root / "speech_server.py").write_text(@SERVER@, encoding="utf-8")
model = @MODEL@
if @CONVERT@:
    print("NQ_STAGE=converting", flush=True)
    made = root / "model"
    subprocess.run(["ct2-transformers-converter", "--model", model, "--output_dir", str(made), "--quantization", "int8_float16", "--force"], check=True)
    from huggingface_hub import hf_hub_download
    import shutil
    for name in ("tokenizer.json", "preprocessor_config.json"):
        try: shutil.copy(hf_hub_download(model, name), made / name)
        except Exception as e: print("not in the model's folder:", name, type(e).__name__, flush=True)
    model = str(made)
libs = [p for s in site.getsitepackages() + [site.getusersitepackages()] for p in glob.glob(f"{s}/nvidia/*/lib")]
env = dict(os.environ, NQ_SPEECH_TOKEN_SHA256="@TOKEN_SHA256@", LD_LIBRARY_PATH=":".join(libs + [os.environ.get("LD_LIBRARY_PATH", "")]))
def start_voice():
    """the live voice's model on the second card: (its process, "") or (None, why not)"""
    import hashlib
    found = {}
    for name, sha in (("@KEPT_FILE@", "@KEPT_SHA256@"), ("@VOICE_FILE@", "@VOICE_SHA256@")):
        files = glob.glob("/kaggle/input/**/" + name, recursive=True)
        if not files: return None, "no " + name
        if hashlib.sha256(open(files[0], "rb").read()).hexdigest() != sha: return None, "another sha256 for " + name
        found[name] = files[0]
    build = "/kaggle/tmp/llama.cpp/build"                # where it was built, which its libraries' paths name
    os.makedirs(build, exist_ok=True)
    subprocess.run(["tar", "xzf", found["@KEPT_FILE@"], "-C", build], check=True)
    os.makedirs("/tmp/voice", exist_ok=True)
    if not os.path.exists("/tmp/voice/mio.gguf"): os.symlink(found["@VOICE_FILE@"], "/tmp/voice/mio.gguf")
    log = open("/tmp/voice/log.txt", "w")
    p = subprocess.Popen([build + "/bin/llama-server", "-m", "/tmp/voice/mio.gguf", "-ngl", "99", "-c", "8192", "-np", "4", "--host", "127.0.0.1", "--port", "8092"],
                         env=dict(os.environ, CUDA_VISIBLE_DEVICES="1"), stdout=log, stderr=subprocess.STDOUT)
    for _ in range(120):
        if p.poll() is not None: return None, "it stopped: " + open("/tmp/voice/log.txt").read()[-300:]
        try:
            urllib.request.urlopen("http://127.0.0.1:8092/health", timeout=2); return p, ""
        except Exception: time.sleep(1)
    p.kill(); return None, "not up in two minutes"
speaking, why = None, "not_asked_for"
if @VOICE@:
    try: speaking, why = start_voice()
    except Exception as e: why = type(e).__name__ + ": " + str(e)[:200]
print("NQ_VOICE=" + ("ready" if speaking else re.sub(r"\s+", "_", why)), flush=True)
print("NQ_STAGE=loading_model", flush=True)
server = subprocess.Popen([sys.executable, str(root / "speech_server.py"), "--model", model, "--port", "8091", "--beam", "@BEAM@"]
                          + (["--voice", "http://127.0.0.1:8092"] if speaking else []), env=env, cwd=str(root))
try:
    deadline = time.time() + 15 * 60
    while True:
        if server.poll() is not None: raise RuntimeError("the recogniser exited before it was ready")
        try: urllib.request.urlopen("http://127.0.0.1:8091/health", timeout=3)
        except urllib.error.HTTPError as e:
            if e.code == 401: break                    # loaded, and its token check is on
        except Exception: pass
        if time.time() > deadline: raise TimeoutError("the recogniser did not come up within 15 minutes")
        time.sleep(2)
    print("NQ_STAGE=model_ready", flush=True)
    def open_tunnel():
        p = subprocess.Popen(["/tmp/cloudflared", "tunnel", "--url", "http://127.0.0.1:8091"], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
        got = threading.Event()
        def follow():
            for line in p.stdout:
                m = re.search(r"https://[a-z0-9]+(?:-[a-z0-9]+)+\.trycloudflare\.com", line)
                if m: print("NQ_SPEECH_TUNNEL=" + m.group(0), flush=True); got.set()
        threading.Thread(target=follow, daemon=True).start()
        give_up = time.time() + 90
        while not got.wait(2):
            if p.poll() is not None or time.time() > give_up: p.kill(); return None
        return p
    for attempt in range(1, 9):
        tunnel = open_tunnel()
        if tunnel: break
        time.sleep(min(60 * attempt, 300))
    else: raise RuntimeError("Cloudflare refused the quick tunnel 8 times")
    while server.poll() is None and tunnel.poll() is None: time.sleep(5)
    raise RuntimeError("the recogniser or the tunnel exited")
except Exception:
    traceback.print_exc(); server.terminate(); raise
'''


def job_source(token: str, model: str = MODEL, beam: int = 1, voice: bool = False) -> str:
    """A name with a slash is a Hugging Face model in the transformers format, except faster-whisper's own, already converted."""
    from live_backend.launch_live_qwen4 import KEPT_FILE, KEPT_SHA256
    convert = "/" in model and "faster" not in model and "ct2" not in model
    return (JOB.replace("@SERVER@", repr(SERVER.read_text(encoding="utf-8"))).replace("@MODEL@", repr(model)).replace("@CONVERT@", repr(convert))
               .replace("@BEAM@", str(int(beam))).replace("@VOICE@", repr(bool(voice))).replace("@KEPT_FILE@", KEPT_FILE).replace("@KEPT_SHA256@", KEPT_SHA256)
               .replace("@VOICE_FILE@", VOICE_FILE).replace("@VOICE_SHA256@", VOICE_SHA256).replace("@TOKEN_SHA256@", hashlib.sha256(token.encode()).hexdigest()))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kernel", required=True)
    ap.add_argument("--connection-file", type=Path, required=True)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--beam", type=int, default=1)
    ap.add_argument("--voice", action="store_true", help="also write the live voice; needs the account's nq-llama-server and nq-mio-voice")
    ap.add_argument("--timeout-seconds", type=int, default=6 * 3600)
    ap.add_argument("--launch", action="store_true")
    a = ap.parse_args()
    conn = a.connection_file.expanduser().resolve()
    if conn.is_relative_to(ROOT.resolve()):
        raise SystemExit("--connection-file must be outside the repository (it holds the token)")
    token = secrets.token_urlsafe(32)
    conn.parent.mkdir(parents=True, exist_ok=True)
    conn.write_text(json.dumps({"kernel": a.kernel, "token": token}), encoding="utf-8")
    if not a.launch:
        print(f"connection file written: {conn}")
        return
    from kaggle_cli import kaggle
    from live_backend.launch_live_qwen4 import KEPT_DATASET
    build = HERE / "live_build_speech"
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir()
    (build / "run_job.py").write_text(job_source(token, a.model, a.beam, a.voice), encoding="utf-8")
    (build / "kernel-metadata.json").write_text(json.dumps({
        "id": a.kernel, "title": a.kernel.rsplit("/", 1)[-1], "code_file": "run_job.py", "language": "python",
        "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
        "dataset_sources": [f"{a.kernel.split('/')[0]}/{name}" for name in (KEPT_DATASET, VOICE_DATASET)] if a.voice else [], "competition_sources": [], "kernel_sources": [], "model_sources": []}, indent=2), encoding="utf-8")
    print(kaggle("kernels", "push", "-p", str(build), "-t", str(a.timeout_seconds), "--accelerator", "NvidiaTeslaT4").strip())


if __name__ == "__main__":
    main()
