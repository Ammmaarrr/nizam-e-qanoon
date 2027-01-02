"""The laptop's side of the AMD setup (D-443). Run in WSL. The NVIDIA setup keeps running beside it, untouched.

    python3 tools/amd/nq_amd.py push  root@HOST      copy what is needed, build the image, fetch the models
    python3 tools/amd/nq_amd.py start root@HOST --hours 3
    python3 tools/amd/nq_amd.py status root@HOST
    python3 tools/amd/nq_amd.py connect root@HOST [--courtroom]     a second API on 8180 (and courtroom on 8200)
    python3 tools/amd/nq_amd.py check                does it score, decide and answer as the NVIDIA cards do?
    python3 tools/amd/nq_amd.py disconnect           stop the second API, the second courtroom and the SSH link
    python3 tools/amd/nq_amd.py stop root@HOST       stop the models; the machine is still charged until you destroy it

It writes to its own folder, ~/nq-amd, only. It never writes simulation/service/.env and never uses the working ports.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("CORPUS_ROOT", "/mnt/e/nizam-data"))
HOME = Path(os.environ.get("NQ_AMD_HOME", Path.home() / "nq-amd"))
LORA = DATA / "finetune/writer-lora/writer-lora-assembly6-step198.gguf"
WORKING_PORTS = {8080, 8100, 8896, 8897, 8898, 8899}          # the NVIDIA setup's; never touched here
LINK = {"search": (8887, 8090), "writer": (8889, 8000), "speech": (8886, 8091)}     # laptop port, the machine's port
API_PORT, COURT_PORT = 8180, 8200
IMAGE = "nizam-amd"

FILES = {                                                      # in the image's /opt/svc: the working setup's own files, as they are
    "run.py": ROOT / "tools/amd/run.py",
    "serve_qwen4.py": ROOT / "ml/courtroom_corpus/kaggle/live_backend/serve_qwen4.py",
    "speech_server.py": ROOT / "simulation/service/app/speech_server.py",
    "nizam/inference/gpu_service.py": ROOT / "nizam/inference/gpu_service.py",
    "models/encoder-gpu-nf4/encoder.json": DATA / "models/encoder-gpu-nf4/encoder.json",
    "models/reranker-gpu-nf4/reranker.json": DATA / "models/reranker-gpu-nf4/reranker.json",
}


def host(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*@[A-Za-z0-9][A-Za-z0-9.-]*", value):
        raise argparse.ArgumentTypeError("write it as user@address")
    return value


def ssh(at: str, *command: str) -> list[str]:
    return ["ssh", "-o", "StrictHostKeyChecking=accept-new", "-o", "ServerAliveInterval=30", at, *command]


def tokens(make: bool = False) -> dict:
    """one secret per service, kept in ~/nq-amd/tokens.json; the machine is given their digests only"""
    f = HOME / "tokens.json"
    if make and not f.exists():
        HOME.mkdir(parents=True, exist_ok=True)
        with open(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as fh:
            json.dump({k: secrets.token_urlsafe(32) for k in LINK}, fh)
    if not f.exists():
        raise SystemExit("no tokens yet: run push first")
    return json.loads(f.read_text())


def bundle() -> bytes:
    """the build folder as a tar: the Dockerfile, the service files, and the digests; no token, no .env, no database"""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        def put(name: str, body: bytes) -> None:
            item = tarfile.TarInfo(name)
            item.size, item.mode = len(body), 0o600 if name.endswith(".env") else 0o644
            tar.addfile(item, io.BytesIO(body))
        put("Dockerfile", (ROOT / "tools/amd/Dockerfile").read_bytes())
        for name, path in FILES.items():
            put(f"svc/{name}", path.read_bytes())
        for name in ("svc/nizam/__init__.py", "svc/nizam/inference/__init__.py"):
            put(name, b"")
        digests = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in tokens(make=True).items()}
        put("digests.env", "".join(f"NQ_{k.upper()}_SHA256={v}\n" for k, v in digests.items()).encode())
    return out.getvalue()


def docker_run(*args: str, name: str = "", detach: bool = False) -> str:
    return " ".join(["docker run", f"-d --name {name}" if detach else "--rm", "--device=/dev/kfd --device=/dev/dri",
                     "--security-opt seccomp=unconfined --network host --ipc host", "--env-file ~/nizam-amd/digests.env",
                     "-v ~/nizam-amd/models:/models -v ~/nizam-amd/run:/run-nq", IMAGE, *args])


def push(at: str) -> None:
    if not LORA.exists():
        raise SystemExit(f"the writer's adapter is not at {LORA}")
    subprocess.run(ssh(at, "mkdir -p ~/nizam-amd/models ~/nizam-amd/run && tar xzf - -C ~/nizam-amd"), input=bundle(), check=True)
    with open(LORA, "rb") as fh:
        subprocess.run(ssh(at, f"cat > ~/nizam-amd/models/{LORA.name}"), stdin=fh, check=True)
    subprocess.run(ssh(at, f"cd ~/nizam-amd && docker build -t {IMAGE} ."), check=True)
    subprocess.run(ssh(at, docker_run("check")), check=True)       # a wrong card is found before 50 GB are fetched
    subprocess.run(ssh(at, docker_run("fetch")), check=True)


def start(at: str, hours: float, one_stream: bool) -> None:
    more = ["--one-stream"] if one_stream else []
    subprocess.run(ssh(at, f"docker rm {IMAGE}-live 2>/dev/null; rm -f ~/nizam-amd/run/stop; "
                           + docker_run("serve", "--hours", str(hours), *more, name=f"{IMAGE}-live", detach=True)), check=True)
    print("started; `status` shows each service as it becomes ready")


def alive(name: str) -> int | None:
    """the process this tool started under `name`, if it is still that process"""
    f = HOME / f"{name}.pid"
    try:
        pid, began = f.read_text().split()
        state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return int(pid) if state[19] == began and state[0] != "Z" else None          # Z: it has ended
    except (OSError, ValueError, IndexError):
        return None


def spawn(name: str, cmd: list[str], cwd: Path, env: dict | None = None) -> None:
    if alive(name):
        raise SystemExit(f"{name} is already running; disconnect first")
    log = open(HOME / f"{name}.log", "ab")
    p = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    began = Path(f"/proc/{p.pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    (HOME / f"{name}.pid").write_text(f"{p.pid} {began}")


def link_command(at: str) -> list[str]:
    ways = [x for here, there in LINK.values() for x in ("-L", f"127.0.0.1:{here}:127.0.0.1:{there}")]
    return ["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-o", "StrictHostKeyChecking=accept-new", "-o", "ServerAliveInterval=30", *ways, at]


def read_env(path: Path) -> dict:
    rows = (x.strip() for x in path.read_text(encoding="utf-8").splitlines()) if path.exists() else ()
    return {k.strip(): v.strip().strip("\"'") for k, _, v in (r.partition("=") for r in rows if "=" in r and not r.startswith("#"))}


def client_env(tok: dict) -> dict:
    """what tools/modal/live_connect.sh gives the API, at this setup's addresses"""
    at = {k: f"http://127.0.0.1:{here}" for k, (here, _) in LINK.items()}
    return dict(NIZAM_WRITER_URL=at["writer"], NIZAM_WRITER_TOKEN=tok["writer"], NIZAM_WRITER_MODEL="qwen4-35b-a3b-q4km",
                NIZAM_CPU_MODELS="off", NIZAM_DENSE_PROFILE="gpu", NIZAM_RERANK_PROFILE="gpu",
                NIZAM_GPU_ENCODER_URL=at["search"], NIZAM_GPU_RERANKER_URL=at["search"], NIZAM_GPU_TOKEN=tok["search"],
                NIZAM_GPU_ENCODER_DIR=str(DATA / "models/encoder-gpu-nf4"), NIZAM_GPU_RERANKER_DIR=str(DATA / "models/reranker-gpu-nf4"),
                NIZAM_GPU_ENCODER_TIMEOUT="30", NIZAM_GPU_RERANKER_TIMEOUT="120", NIZAM_RERANK_COURT_NAMES="on",
                NIZAM_SPEECH_URL=at["speech"], NIZAM_SPEECH_TOKEN=tok["speech"], NIZAM_API_LOG_DIR=str(HOME))


def database_env() -> dict:
    """the database settings `./nz api start` uses, read from infra/.env and passed on; never printed or written"""
    env = read_env(ROOT / "infra/.env")
    env["POSTGRES_DB"] = env.get("NIZAM_CLEAN_DB", "nizam_clean")
    if env.get("NIZAM_API_DB_PASSWORD"):
        env.update(POSTGRES_USER="nizam_api", POSTGRES_PASSWORD=env["NIZAM_API_DB_PASSWORD"])
    return env | {"NIZAM_DB_APP": "nizam-api-amd", "PYTHONPATH": "."}


def court_env(tok: dict) -> dict:
    at = {k: f"http://127.0.0.1:{here}" for k, (here, _) in LINK.items()}
    return read_env(ROOT / "simulation/service/.env") | dict(
        NQ_LLM_MODE="kaggle_tunnel", NQ_KAGGLE_TUNNEL_URL=at["writer"], NQ_KAGGLE_TUNNEL_TOKEN=tok["writer"], NQ_KAGGLE_MODEL="Qwen/Qwen4-35B-A3B",
        NQ_LAW_LIBRARY_URL=f"http://127.0.0.1:{API_PORT}", NQ_SPEECH_URL=at["speech"], NQ_SPEECH_TOKEN=tok["speech"], NQ_VOICE_WARM="false")


def court_copy() -> Path:
    """the courtroom keeps its hearings beside its code, so the second one runs from a copy: the two never share a hearing"""
    src, dst = ROOT / "simulation", HOME / "simulation"
    shutil.rmtree(dst, ignore_errors=True)                      # links inside it are removed, not followed
    leave = shutil.ignore_patterns(".env", "runtime", "voice_models", "tests", "__pycache__")
    for part in ("service", "legal", "evaluation"):
        shutil.copytree(src / part, dst / part, ignore=leave)
    (dst / "service/voice_models/cache").mkdir(parents=True)
    for item in (src / "service/voice_models").iterdir() if (src / "service/voice_models").is_dir() else ():
        if item.name != "cache":
            (dst / "service/voice_models" / item.name).symlink_to(item)
    if (src / "voice_pack").is_dir():
        (dst / "voice_pack").symlink_to(src / "voice_pack")
    return dst


def get(url: str, token: str = "", timeout: float = 20) -> int:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"} if token else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except OSError:
        return 0


def wait(url: str, name: str, token: str = "", limit: int = 90) -> None:
    end = time.time() + limit
    while get(url, token) != 200:
        if time.time() > end or not alive(name):
            raise SystemExit(f"{url} does not answer; see {HOME / (name + '.log')}")
        time.sleep(2)


def connect(at: str, courtroom: bool) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    tok = tokens()
    spawn("link", link_command(at), ROOT)
    for k, path in (("writer", "/ready"), ("search", "/health"), ("speech", "/health")):
        wait(f"http://127.0.0.1:{LINK[k][0]}{path}", "link", tok[k])
        print(f"{k}: ready")
    spawn("api", [str(ROOT / ".venv/bin/python"), "-m", "uvicorn", "nizam.api.library:create_app", "--factory", "--host", "0.0.0.0",
                  "--no-access-log", "--port", str(API_PORT)], ROOT, dict(os.environ, **database_env(), **client_env(tok)))
    wait(f"http://127.0.0.1:{API_PORT}/v1/law/collections/popular", "api")
    address = subprocess.run(["hostname", "-I"], capture_output=True, text=True).stdout.split()[0]
    print(f"AMD API: http://{address}:{API_PORT}   (the working one stays on 8080)")
    if courtroom:
        spawn("courtroom", [str(Path.home() / "simvenv/bin/python"), "-m", "uvicorn", "service.app.main:app", "--host", "0.0.0.0", "--port", str(COURT_PORT)],
              court_copy(), dict(os.environ, **court_env(tok)))
        wait(f"http://127.0.0.1:{COURT_PORT}/health", "courtroom")
        print(f"AMD courtroom: http://{address}:{COURT_PORT}   (the working one stays on 8100)")


def disconnect() -> None:
    for name in ("courtroom", "api", "link"):
        if pid := alive(name):                                  # only a process this tool started
            os.kill(pid, signal.SIGTERM)
            print(f"{name} stopped")
        (HOME / f"{name}.pid").unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    for name in ("push", "start", "status", "connect", "stop"):
        p = sub.add_parser(name)
        p.add_argument("at", type=host, metavar="user@address")
        if name == "start":
            p.add_argument("--hours", type=float, default=3.0)
            p.add_argument("--one-stream", action="store_true")
        if name == "connect":
            p.add_argument("--courtroom", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--baseline", type=Path, default=ROOT / "evals/results/gate-features-dev-f5-on.json")
    sub.add_parser("disconnect")
    a = ap.parse_args()
    if a.what == "push":
        push(a.at)
    elif a.what == "start":
        start(a.at, a.hours, a.one_stream)
    elif a.what == "status":
        subprocess.run(ssh(a.at, "tail -n 12 ~/nizam-amd/run/events.jsonl; cat ~/nizam-amd/run/peak.json 2>/dev/null; echo; "
                                 f"docker ps --filter name={IMAGE}-live --format '{{{{.Status}}}}'"))
    elif a.what == "connect":
        connect(a.at, a.courtroom)
    elif a.what == "check":
        env = dict(os.environ, **database_env(), **client_env(tokens()))
        raise SystemExit(subprocess.run([str(ROOT / ".venv/bin/python"), str(ROOT / "tools/amd/check.py"), "--baseline", str(a.baseline),
                                         "--out", str(HOME)], cwd=ROOT, env=env).returncode)
    elif a.what == "disconnect":
        disconnect()
    else:
        subprocess.run(ssh(a.at, "touch ~/nizam-amd/run/stop"), check=True)
        print("the models are stopping. The machine is STILL CHARGED until you destroy it in the provider's console.")


if __name__ == "__main__":
    main()
