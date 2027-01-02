"""D-346: the live launcher serves exactly the adapter the writer pins, loaded unapplied, and --no-lora serves the base."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "ml/courtroom_corpus/kaggle/live_backend"


@pytest.fixture(scope="module")
def launcher():
    sys.path.insert(0, str(LIVE))
    import launch_live_qwen4 as L
    return L


def test_the_launcher_and_the_writer_pin_the_same_adapter(launcher):
    from nizam.generation.writer_adapter import SHIPPED
    assert (launcher.LORA_FILE, launcher.LORA_SHA256) == (SHIPPED["file"], SHIPPED["sha256"])


def _kept_check(launcher, monkeypatch, tmp_path, *, cpu, data, devices="CUDA0: Tesla T4", asked="1"):
    """the job's own kept_server(), run here on a stand-in machine"""
    import glob
    import hashlib
    import io
    import re
    import subprocess
    from types import SimpleNamespace
    monkeypatch.setenv("NQ_KEPT_SERVER", asked)
    monkeypatch.setattr(launcher, "KEPT_SHA256", hashlib.sha256(b"the kept build").hexdigest())
    src = launcher.job_source("t" * 43)
    body = src[src.index("def kept_server():"):src.index("why_built = kept_server()")]
    kept = tmp_path / launcher.KEPT_FILE
    if data is not None:
        kept.write_bytes(data)
    monkeypatch.setattr(glob, "glob", lambda *a, **k: [str(kept)] if data is not None else [])
    ran = []

    def opened(path, *a, **k):
        return io.StringIO(f"processor : 0\nflags\t\t: {cpu}\n") if path == "/proc/cpuinfo" else open(path, *a, **k)
    space = dict(re=re, os=SimpleNamespace(makedirs=lambda *a, **k: None), sh=ran.append, open=opened, subprocess=SimpleNamespace(
        run=lambda *a, **k: subprocess.CompletedProcess(a, 0, "Available devices:\n " + devices, "")))
    exec(body, space)                                      # noqa: S102 -- our own launcher's text
    return space["kept_server"](), ran


CPU = "fpu avx2 fma f16c bmi2 avx512f avx512cd avx512bw avx512dq avx512vl"


def test_the_kept_server_is_used_only_when_it_is_the_one_and_fits_the_machine(launcher, monkeypatch, tmp_path):
    """D-451: a wrong file, an older processor or a build that finds no card is never served: the session builds its own"""
    def check(**k):
        return _kept_check(launcher, monkeypatch, tmp_path, **({"cpu": CPU, "data": b"the kept build"} | k))
    why, ran = check()
    assert why == "" and ran[0].startswith("tar xzf ")
    assert check(asked="")[0] == "not asked for"
    assert check(data=b"another")[0] == "another sha256"
    assert "avx512" in check(cpu="fpu avx2 fma f16c bmi2")[0]
    assert check(devices="none")[0].startswith("it does not start here")
    assert check(data=None)[0] == "no kept file attached"


def test_a_kept_server_of_another_commit_stops_the_launch(launcher, monkeypatch):
    monkeypatch.setenv("NQ_KEPT_SERVER", "1")
    monkeypatch.setattr(launcher, "LLAMA_CPP", "0" * 40)
    with pytest.raises(SystemExit, match="another commit"):
        launcher.job_source("t" * 43)


def test_the_job_loads_the_adapter_unapplied_after_its_hash_check(launcher):
    src = launcher.job_source("t" * 43)
    ast.parse(src)
    assert f'"{launcher.LORA_SHA256}"' in src and "--lora-init-without-apply" in src
    assert src.index("writer_adapter_checked") < src.index("starting_qwen4")
    assert "t" * 43 not in src                                   # the token itself never reaches Kaggle


def test_no_lora_serves_the_base_alone(launcher):
    src = launcher.job_source("t" * 43, lora=False)
    ast.parse(src)
    assert 'if "":' in src                                       # the adapter block never runs


def _draft_check(launcher, monkeypatch, tmp_path, *, asked="1", content=b"the build", devices="CUDA0: T4\n CUDA1: T4", hub=None):
    """the job's own draft_server(), run on a stand-in machine: (why not, the commands it ran, the drafting model)"""
    import hashlib
    import io
    import re
    import subprocess
    from types import SimpleNamespace
    monkeypatch.setenv("NQ_WRITER_DRAFT", asked)
    monkeypatch.setattr(launcher, "BENCH_PROMPTS", "")
    monkeypatch.setattr(launcher, "DRAFT_BUILD", {"a.tar.gz": hashlib.sha256(b"the build").hexdigest()})
    src = launcher.job_source("t" * 43)
    ast.parse(src)
    body = src[src.index("DRAFT_DIR, draft_model"):src.index("why_no_draft = draft_server()")]
    monkeypatch.setitem(sys.modules, "huggingface_hub", SimpleNamespace(hf_hub_download=hub or (lambda repo, f, revision, local_dir: f"{local_dir}/{f}")))
    ran = []
    space = dict(re=re, os=SimpleNamespace(makedirs=lambda *a, **k: None, environ={}), sh=ran.append,
                 open=lambda *a, **k: io.BytesIO(content),
                 subprocess=SimpleNamespace(run=lambda *a, **k: subprocess.CompletedProcess(a, 0, devices, "")))
    exec(body, space)                                      # noqa: S102 -- our own launcher's text
    return space["draft_server"](), ran, space["draft_model"]


def test_the_writer_drafts_unless_told_not_to_and_when_every_file_checks_out(launcher, monkeypatch, tmp_path):
    """D-452, D-456 (on by default): anything else serves as before, and the log says why"""
    def gone(*a, **k):
        raise OSError("no such revision")

    def check(**k):
        return _draft_check(launcher, monkeypatch, tmp_path, **k)
    why, ran, model = check()
    assert why == "" and model.endswith(launcher.DRAFT_FILE) and f"/{launcher.DRAFT_TAG}/a.tar.gz" in ran[0]
    assert check(asked="")[0] == ""
    assert check(asked="0")[0] == "not asked for" and check(asked="0")[1] == []
    assert check(content=b"another")[0].startswith("another sha256")
    assert check(devices="CUDA0: T4")[0].startswith("it does not find both cards")
    assert check(hub=gone)[0].startswith("not fetched")


def test_drafting_serves_the_same_command_with_the_draft_flags_added(launcher, monkeypatch):
    monkeypatch.setenv("NQ_WRITER_DRAFT", "1")
    monkeypatch.setattr(launcher, "BENCH_PROMPTS", "")
    src = launcher.job_source("t" * 43)
    block = src[src.index("BASE_CMD = ("):src.index("# D-394: the writer-speed techniques")]
    out = {}
    for why in ("", "not asked for"):
        space = dict(paths=["M"], lora_arg=" --lora L --lora-init-without-apply", why_no_draft=why, DRAFT_DIR="/d", draft_model="D.gguf")
        exec(block, space)                                 # noqa: S102
        out[why] = space["BASE_CMD"]
    was, now = out["not asked for"], out[""]
    assert " -md " not in was and was.startswith("exec /kaggle/tmp/llama.cpp/build/bin/llama-server -m M ")
    assert now.startswith("exec env LD_LIBRARY_PATH=/d:$LD_LIBRARY_PATH /d/llama-server -m M ")
    assert now.split("llama-server", 1)[1] == was.split("/llama-server", 1)[1] + " -md D.gguf" + launcher.DRAFT_FLAGS
    monkeypatch.setattr(launcher, "BENCH_PROMPTS", "x.json")
    with pytest.raises(SystemExit):
        launcher.job_source("t" * 43)


def test_the_setting_graded_is_the_setting_served(launcher):
    sys.path.insert(0, str(ROOT / "tools/kaggle"))
    import writer_draft_bench as B
    file, flags = B.WAYS["red7p"]
    assert file == f"{launcher.DRAFT_REPO}@{launcher.DRAFT_REV}/{launcher.DRAFT_FILE}"
    assert sorted(flags.replace(" -md @DRAFT@", "").split()) == sorted(launcher.DRAFT_FLAGS.split())
