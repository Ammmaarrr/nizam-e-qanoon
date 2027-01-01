"""D-443: the AMD setup serves the NVIDIA setup's models with its flags, and leaves that setup alone."""
import ast
import io
import json
import re
import sys
import tarfile
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools/amd")]
import check as CHECK  # noqa: E402
import nq_amd as AMD  # noqa: E402
import run as RUN  # noqa: E402

LIVE = (ROOT / "tools/modal/live_l40s.py").read_text(encoding="utf-8")
DIGESTS = {"writer": "a" * 64, "search": "b" * 64, "speech": "c" * 64}


def live_pins() -> dict:
    """the NVIDIA launch's constants, read without importing it (it needs the modal package)"""
    out = {}
    for node in ast.parse(LIVE).body:
        if isinstance(node, ast.Assign):
            target = node.targets[0]
            try:
                value = eval(compile(ast.Expression(node.value), "live", "eval"), {"range": range}, dict(out))  # noqa: S307 -- our own file
            except Exception:  # noqa: BLE001 -- not a plain constant
                continue
            names = [target] if isinstance(target, ast.Name) else target.elts if isinstance(target, ast.Tuple) else []
            out |= dict(zip([n.id for n in names], [value] if isinstance(target, ast.Name) else value))
    return out


def test_the_pins_are_the_nvidia_setups():
    pins = live_pins()
    for name in ("REPO", "REV", "FILES", "ALIAS", "CTX", "SLOTS", "CACHE_RAM_MIB", "LORA_FILE", "LORA_SHA256", "ENCODER", "RERANKER"):
        assert getattr(RUN, name) == pins[name], name
    docker = (ROOT / "tools/amd/Dockerfile").read_text(encoding="utf-8")
    assert f"LLAMA_CPP={pins['LLAMA_CPP']}" in docker and re.search(r"^FROM rocm/pytorch@sha256:[0-9a-f]{64}$", docker, re.M)
    for pin in ("transformers==4.51.3", "accelerate==1.6.0"):
        assert pin in docker and pin in LIVE


def test_the_writers_flags_are_the_nvidia_setups():
    live = LIVE[LIVE.index("bin/llama-server"):LIVE.index("--lora-init-without-apply")] + "--lora-init-without-apply"
    flags = lambda text: set(re.findall(r"(?<![\w-])-{1,2}[a-z][a-z-]*", text))  # noqa: E731
    ours = RUN.llama_command("G", "L")
    assert flags(live) == {x for x in ours if x.startswith("-")}
    for pair in ("-ngl 999", "--split-mode layer", "-ot per_layer_token_embd=CPU", "--lazy-mode off", "--load-mode none"):
        assert pair in live and pair in " ".join(ours)


def test_nothing_listens_beyond_the_machine():
    for s in RUN.services("G", "L", DIGESTS):
        assert "0.0.0.0" not in " ".join(s["cmd"]) and s["url"].startswith("http://127.0.0.1:")
    assert '"127.0.0.1"' in (ROOT / "simulation/service/app/speech_server.py").read_text(encoding="utf-8")    # its only address
    link = AMD.link_command("root@1.2.3.4")
    assert all(x.startswith("127.0.0.1:") for a, x in zip(link, link[1:]) if a == "-L")


def test_the_working_setup_is_left_alone():
    ours = {here for here, _ in AMD.LINK.values()} | {AMD.API_PORT, AMD.COURT_PORT}
    assert len(ours) == 5 and not ours & AMD.WORKING_PORTS
    code = (ROOT / "tools/amd/nq_amd.py").read_text(encoding="utf-8")
    assert "pkill" not in code and "nz api" not in code.replace("`./nz api start`", "")
    writes = re.findall(r"^.*(?:write_text|write_bytes|os\.open|copytree|symlink_to|rmtree|open\([^)]*\"[wa]).*$", code, re.M)
    assert writes and all(re.search(r"HOME|dst", x) or "os.open(f," in x or "fileobj=out" in x for x in writes), writes


def test_only_digests_leave_the_laptop(tmp_path, monkeypatch):
    monkeypatch.setattr(AMD, "HOME", tmp_path)
    monkeypatch.setattr(AMD, "FILES", {k: v if v.exists() else ROOT / "nz" for k, v in AMD.FILES.items()})
    body = AMD.bundle()
    secrets = AMD.tokens()
    with tarfile.open(fileobj=io.BytesIO(body)) as tar:
        files = {m.name: tar.extractfile(m).read() for m in tar.getmembers()}
    assert set(secrets) == {"writer", "search", "speech"} and len(set(secrets.values())) == 3
    assert not any(t.encode() in b for t in secrets.values() for b in files.values())
    assert files["digests.env"].count(b"_SHA256=") == 3
    assert {n for n in files if n.endswith(".env")} == {"digests.env"}
    for name in ("run.py", "serve_qwen4.py", "speech_server.py"):
        assert files[f"svc/{name}"] == AMD.FILES[name].read_bytes()             # the working files, unedited


@pytest.mark.parametrize("bad", ["-oProxyCommand=x", "root@-x", "root@a;b", "root@a b", "nohost"])
def test_an_address_cannot_carry_a_command(bad):
    with pytest.raises(Exception):
        AMD.host(bad)
    assert AMD.host("root@203.0.113.7") == "root@203.0.113.7"


def test_the_second_courtroom_has_its_own_hearings(tmp_path, monkeypatch):
    src = tmp_path / "repo/simulation"
    for f in ("service/app/config.py", "service/.env", "service/runtime/trial_sessions.json", "service/voice_models/en.onnx",
              "service/voice_models/cache/a.wav", "legal/x.yaml", "evaluation/suite.py", "voice_pack/index.json"):
        (src / f).parent.mkdir(parents=True, exist_ok=True)
        (src / f).write_text("original")
    monkeypatch.setattr(AMD, "ROOT", tmp_path / "repo")
    monkeypatch.setattr(AMD, "HOME", tmp_path / "home")
    for _ in range(2):                                                          # the second time replaces the first copy
        dst = AMD.court_copy()
        assert not (dst / "service/runtime").exists() and not (dst / "service/.env").exists()
        assert not list((dst / "service/voice_models/cache").iterdir()) and (dst / "service/voice_models/en.onnx").read_text() == "original"
    assert (src / "service/voice_models/en.onnx").exists() and (src / "voice_pack/index.json").exists()


def service(name, code, tmp_path):
    return dict(name=name, cmd=[sys.executable, "-c", code], env={}, url=name, ready=200, limit=20)


def supervise(tmp_path, wanted, up=lambda url, code: True, hours=1.0):
    return RUN.supervise(wanted, hours, tmp_path, up=up, tick=0.05, memory=lambda: {"gpu_mib": 1})


def test_a_failed_service_stops_the_others(tmp_path):
    mark = tmp_path / "ended"
    keep = f"import signal,sys,time\nsignal.signal(15,lambda *a:(open({str(mark)!r},'w').close(),sys.exit()))\nopen({str(tmp_path / 'up')!r},'w').close()\ntime.sleep(60)"
    up = lambda url, code: (tmp_path / "up").exists()  # noqa: E731
    why = supervise(tmp_path, [service("first", keep, tmp_path), service("second", "raise SystemExit(3)", tmp_path)], up)
    assert why == "second exited"
    if sys.platform != "win32":
        assert mark.exists()


def test_the_stop_file_and_the_time_limit(tmp_path):
    threading.Thread(target=lambda: (time.sleep(0.6), (tmp_path / "stop").touch()), daemon=True).start()
    assert supervise(tmp_path, [service("one", "import time;time.sleep(60)", tmp_path)]) == "stop file"
    assert supervise(tmp_path, [service("one", "import time;time.sleep(60)", tmp_path)], hours=0.0001) == "time limit"
    assert json.loads((tmp_path / "peak.json").read_text()) == {"gpu_mib": 1}


def test_the_comparison_catches_a_changed_decision():
    cal = json.loads((ROOT / "nizam/retrieval/gate_calibration.json").read_text(encoding="utf-8"))
    base = json.loads((ROOT / "evals/results/gate-features-dev-f5-on.json").read_text(encoding="utf-8"))["cases"]
    same = CHECK.compare(base, base, cal)
    assert same["questions"] == 305 and not same["decisions_changed"] and same["score_difference_max"] == 0
    other = json.loads(json.dumps(base))
    case = next(c for c, r in base.items() if not r["veto"] and r["modes"]["gpu-nf4"]["features"]["top"] > 8)
    other[case]["modes"]["gpu-nf4"]["features"]["top"] = -9.0
    assert [x["case"] for x in CHECK.compare(other, base, cal)["decisions_changed"]] == [case]
    other.pop(case)
    assert CHECK.compare(other, base, cal)["only_one_run"] == [case]


@pytest.mark.skipif(not Path("/proc/self/stat").exists(), reason="Linux only")
def test_only_its_own_running_process_is_ever_stopped(tmp_path, monkeypatch):
    monkeypatch.setattr(AMD, "HOME", tmp_path)
    AMD.spawn("api", [sys.executable, "-c", "raise SystemExit(1)"], tmp_path)
    time.sleep(0.5)
    assert AMD.alive("api") is None                                              # ended, though not yet collected
    AMD.spawn("api", [sys.executable, "-c", "import time;time.sleep(60)"], tmp_path)
    pid = AMD.alive("api")
    (tmp_path / "link.pid").write_text("1 0")                                    # another program now has that number
    AMD.disconnect()
    time.sleep(0.5)
    assert pid and pid != 1 and not list(tmp_path.glob("*.pid"))
    assert Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] == "Z"
