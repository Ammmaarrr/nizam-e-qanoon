"""speed_grade.py RESULTS OUT : grade the speed test (D-252) -- how fast, and whether the answers are the same.

For each configuration: wall time, answers and written tokens per hour, reading and writing speed; replies identical to
the baseline's (base_pinned, today's setup) byte for byte, and where the first difference falls; then every reply
through the production checks (tools/finetune/grading.py) against the database as it is now. One greedy reply per
prompt and 16 prompts: the grades say whether a configuration breaks something, not which is better by a case or two.
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.render import DatabaseReader  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402

F = Path("/mnt/e/nizam-data/finetune")
BASE = "base_pinned"


def packets(ids):
    want = {}
    for rid in ids:
        d, qid = rid.split(":", 1)
        want.setdefault(d, set()).add(qid)
    out = {}
    for d, qids in want.items():
        for line in open(F / d / "prompts.jsonl", encoding="utf-8"):
            r = json.loads(line)
            if r["qid"] in qids:
                out[f"{d}:{r['qid']}"] = from_record(r["packet"])
    return out


def main() -> int:
    res = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    pk, reader = packets(res["prompts"]), DatabaseReader()
    assert set(pk) == set(res["prompts"]), "a prompt's packet was not found"
    base = {r["request_id"]: r for r in res["configs"][BASE]["replies"]}
    rows = {}
    for name, c in res["configs"].items():
        if c.get("error"):
            rows[name] = dict(failed_to_start=True, why=[x for x in c["error"].split("\\n") if " E " in x][:2])
            continue
        rep = {r["request_id"]: r for r in c["replies"]}
        g = {k: grade(pk[k], k.split(":", 1)[1], r["text"], r.get("finish"), reader) for k, r in rep.items()}
        t = [r["timings"] for r in rep.values() if r.get("timings")]
        same = {k: r["text"] == base[k]["text"] for k, r in rep.items()}
        rows[name] = dict(
            answers=len(rep), wall_s=c["wall_s"], answers_per_hour=c["answers_per_hour"],
            speedup=round(res["configs"][BASE]["wall_s"] / c["wall_s"], 2),
            tokens_written=c["completion_tokens"], tokens_per_hour=round(3600 * c["completion_tokens"] / c["wall_s"]),
            read_tok_s=round(st.median(x["prompt_per_second"] for x in t), 0),
            write_tok_s=round(st.median(x["predicted_per_second"] for x in t), 2),
            median_seconds=st.median(r["seconds"] for r in rep.values()),
            gpu_loaded=c.get("gpu_loaded"), identical_to_base=sum(same.values()),
            cut_off=sum(r.get("finish") != "stop" for r in rep.values()),
            verified=sum(x.verified for x in g.values()), clean=sum(x.clean for x in g.values()),
            claims=sum(x.claims for x in g.values()),
            grades={k: dict(outcome=x.outcome, clean=x.clean, same=same[k], reason=x.reason[:160]) for k, x in g.items()})
    for name, r in rows.items():
        if "grades" in r:
            b = rows[BASE]["grades"]
            r["clean_lost"] = [k for k, v in r["grades"].items() if b[k]["clean"] and not v["clean"]]
            r["clean_gained"] = [k for k, v in r["grades"].items() if v["clean"] and not b[k]["clean"]]
    Path(sys.argv[2]).write_text(json.dumps(dict(source=sys.argv[1], builds=res["builds"], baseline=BASE, configs=rows),
                                            indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{'config':13} {'ans/h':>6} {'x':>5} {'tok/h':>6} {'read/s':>6} {'write/s':>7} same clean verif cut lost/gained tokens")
    for n, r in rows.items():
        if r.get("failed_to_start"):
            print(f"{n:13} did not start")
            continue
        print(f"{n:13} {r['answers_per_hour']:6} {r['speedup']:5} {r['tokens_per_hour']:6} {r['read_tok_s']:6.0f} "
              f"{r['write_tok_s']:7} {r['identical_to_base']:4} {r['clean']:5} {r['verified']:5} {r['cut_off']:3} "
              f"{len(r['clean_lost'])}/{len(r['clean_gained'])} {r['tokens_written']:7}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
