"""D-452: the drafting speed test serves nothing, and its reference is the writer as it is served."""
import base64
import json
import re
import sys
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools" / "kaggle")]
import writer_draft_bench as B  # noqa: E402

P = [{"run": "r", "messages": [{"role": "user", "content": "q"}], "schema": {}, "recorded": "x"}]


def _config(src):
    return json.loads(zlib.decompress(base64.b64decode(re.search(r'b64decode\("([^"]+)"\)', src).group(1))))


def test_the_reference_starts_with_the_flags_the_live_launcher_serves_with():
    src = B.job(P, ["old:default", "new:mtp3"])
    compile(src, "job", "exec")
    c = _config(src)
    served = re.search(r"BASE_CMD = \((.*?)\+ lora_arg\)", B.live.JOB, re.S).group(1)
    for flag in re.findall(r"(?<![\w-])(-{1,2}[a-z][a-z-]*)(?= )", served.replace("'", " ")):
        assert flag in c["cmd"], flag
    assert f"-c {B.live.CTX} -np {B.live.SLOTS} " in c["cmd"] and c["ways"]["default"] == ["", ""]
    assert c["rev"] == B.live.REV and c["kept_sha"] == B.live.KEPT_SHA256


def test_it_opens_no_tunnel_and_names_every_download_by_revision_or_hash():
    src = B.job(P, ["new:red7"])
    assert "cloudflared" not in src and "tunnel" not in src
    assert all(re.search(r"@[0-9a-f]{40}/", f) for f, _ in B.WAYS.values() if f)
    assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in B.NEW.values())


def test_an_unknown_run_is_refused():
    with pytest.raises(SystemExit):
        B.job(P, ["old:faster"])


def test_a_whole_split_comes_from_a_dataset_and_runs_in_the_live_number_of_slots():
    src = B.job([], ["new:red7p"], "prompts.bin", B.live.SLOTS, 8000)
    compile(src, "job", "exec")
    c = _config(src)
    assert c["prompts"] == [] and c["prompts_file"] == "prompts.bin" and c["parallel"] == B.live.SLOTS and c["max_tokens"] == 8000
    assert _config(B.job(P, ["new:red7p"]))["parallel"] == 1


def test_the_regrade_pairs_questions_and_counts_what_was_lost_and_won():
    sys.path[:0] = [str(ROOT / "evals")]
    import writer_draft_grade as G
    r = G.compare({"a": True, "b": True, "c": False, "d": True}, {"a": True, "b": False, "c": True, "x": True})
    assert (r["questions"], r["base"], r["new"], r["lost"], r["won"], r["p"]) == (3, 2, 2, ["b"], ["c"], 1.0)
    assert G.mcnemar(0, 6) == pytest.approx(0.03125)
