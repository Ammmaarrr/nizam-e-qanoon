"""exact_citation_eval.py --split dev|test : the exact-citation rule (D-191) on the golden cases that are a citation and
nothing else. For each such case: the gate's decision before (the calibrated p alone) and after (p, then the rule), and
whether a pass is correct: an answerable case's resolved unit is a necessary gold unit or contains one; an abstain case
must not pass. The test split is read once per decision (docs/10)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.retrieval import aliases  # noqa: E402
from nizam.retrieval import gate as G  # noqa: E402
from nizam.retrieval.query import FRAME, parse  # noqa: E402
from nizam.storage.db import connect  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402


def citation_only(text: str) -> bool:
    s = parse(text)
    if not s.citations or any(c.start < 0 for c in s.citations):
        return False
    rest = s.text
    for c in sorted(s.citations, key=lambda c: -c.start):
        rest = rest[:c.start] + " " + rest[c.end:]
    return all(w in FRAME or w in G.LOOKUP_WORDS or aliases.roman_frame(w)
               for w in (x.lower().strip("'") for x in re.findall(r"[^\W_]+", rest)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=("dev", "test"))
    ap.add_argument("--out")
    a = ap.parse_args()
    keep = set(json.loads((ROOT / "evals/golden/split-v1.json").read_text(encoding="utf-8"))[a.split])
    rows = []
    for f in sorted((ROOT / "evals/golden").glob("golden-pk-v1-set*.draft.jsonl")):
        for line in open(f, encoding="utf-8"):
            d = json.loads(line)
            if d["caseId"] not in keep or not citation_only(d["question"]["text"]):
                continue
            j = d["scope"]["jurisdiction"]
            juris = ("fed",) if j in ("fed", "foreign") else (j, "fed")
            flt = Filters(as_of=date.fromisoformat(d["scope"]["asOf"]), jurisdictions=juris)
            out = G.retrieve(d["question"]["text"], flt, assemble=False)
            g = out.gate
            p, tau = g.get("p"), g.get("tau")
            before = "pass" if (p is not None and tau is not None and p >= tau) else "abstain"
            after = "pass" if isinstance(out, G.GroundingContext) else "abstain"
            gold = [u["path"] for u in (d["retrievalGold"].get("necessaryUnits") or [])]
            hit = None
            if after == "pass":
                cited = [i.unit_id for i in out.items if i.via_citation]
                with connect() as c, c.cursor() as cur:
                    cur.execute("SELECT path::text FROM provision WHERE id = ANY(%s::uuid[])", (cited,))
                    paths = [r[0] for r in cur.fetchall()]
                hit = bool(gold) and all(any(gp == up or gp.startswith(up + ".") for up in paths) for gp in gold)
            rows.append(dict(case=d["caseId"], q=d["question"]["text"], outcome=d["expectedOutcome"], p=p, tau=tau,
                             before=before, after=after, rule=g.get("rule"), correct=hit))
    answerable = [r for r in rows if r["outcome"] in ("answer", "conditional")]
    summary = dict(
        split=a.split, citation_only_cases=len(rows), answerable=len(answerable),
        passed_before=sum(r["before"] == "pass" for r in answerable),
        passed_after=sum(r["after"] == "pass" for r in answerable),
        passed_by_rule=sum(r["rule"] == "exact_citation" for r in rows),
        correct_after=sum(bool(r["correct"]) for r in answerable if r["after"] == "pass"),
        unanswerable_passed=sum(r["after"] == "pass" for r in rows if r["outcome"] not in ("answer", "conditional")))
    print(json.dumps(summary, indent=1))
    for r in rows:
        print(f"  {r['case']:10} {r['before']:7} -> {r['after']:7} rule={r['rule']} correct={r['correct']} "
              f"p={r['p']} | {r['q'][:60]}")
    if a.out:
        Path(a.out).write_text(json.dumps(dict(summary=summary, cases=rows), indent=1, ensure_ascii=False),
                               encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
