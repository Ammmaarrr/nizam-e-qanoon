"""writer_draft_grade.py REPLIES.jsonl [--out FILE] : D-452, does a writer that drafts answer as well as the one served?

Grades golden-dev replies made by tools/kaggle/writer_draft_bench.py (--prompts-dataset) and the served writer's own stored
replies to the same prompts (policy/10, D-351) through the production checks (tools/finetune/grading.py: T0, the database
renderer, T1, T4), both with today's checks, and compares them question by question (exact McNemar on verified).

    uv run --no-sync python evals/writer_draft_grade.py /mnt/e/nizam-data/writerdraft/dev6/draft_bench.jsonl --out evals/results/NAME.json
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.generation.packet import from_record  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402

STORED = Path("/mnt/e/nizam-data/finetune/golddev-cmp")


def mcnemar(b: int, c: int) -> float:
    """two-sided exact p for b against c discordant pairs"""
    n = b + c
    return 1.0 if not n else min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def compare(base: dict, new: dict) -> dict:
    """{question: verified} twice -> the counts over the questions both have"""
    both = [q for q in base if q in new]
    lost, won = [q for q in both if base[q] and not new[q]], [q for q in both if new[q] and not base[q]]
    return dict(questions=len(both), base=sum(base[q] for q in both), new=sum(new[q] for q in both), lost=lost, won=won,
                p=round(mcnemar(len(lost), len(won)), 3))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("replies", type=Path, nargs="?")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    from nizam.generation.render import DatabaseReader
    reader, packets, stored = DatabaseReader(), {}, {}
    for h in "ab":
        d = STORED / f"p10-{h}"
        for p in json.loads((d / "prompts.json").read_text(encoding="utf-8")):
            packets[p["request_id"]] = from_record(p["packet"])
        for r in json.loads((d / "results.json").read_text(encoding="utf-8"))["replies"]:
            stored[r["request_id"]] = (r.get("text") or "", r.get("finish") or "stop")
    sets = {"served": stored}
    if a.replies:
        for r in map(json.loads, a.replies.read_text(encoding="utf-8").splitlines()):
            sets.setdefault(r["run"], {})[r["prompt"]] = (r.get("text") or "", r.get("finish") or "error")
    graded = {name: {q: grade(packets[q], q, t, f, reader) for q, (t, f) in rs.items() if q in packets} for name, rs in sets.items()}
    ok = {n: {q: bool(g.verified) for q, g in gs.items()} for n, gs in graded.items()}
    out = {"runs": {}, "against_served": {}, "failures": {}}
    for n, gs in graded.items():
        out["runs"][n] = dict(replies=len(gs), verified=sum(ok[n].values()), clean=sum(g.clean for g in gs.values()),
                              withheld=sum(bool(g.withheld) for g in gs.values()),
                              fails=dict(collections.Counter(g.reason.split(":")[0][:60] for g in gs.values() if not g.verified).most_common(12)))
        out["failures"][n] = {q: f"{g.outcome} {g.reason[:220]}" for q, g in gs.items() if not g.verified}
        if n != "served":
            out["against_served"][n] = compare(ok["served"], ok[n])
    if a.out:
        a.out.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("runs", "against_served")}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
