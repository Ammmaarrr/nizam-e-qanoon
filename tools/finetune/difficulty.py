"""difficulty.py DIR [--graded graded.json] : how hard each training prompt is, read from its evidence (D-233).

Rejection sampling keeps a prompt only when a reply is clean, and hard prompts fail more often, so a sampled set drifts
toward easy questions (the pilot's open form: 33/44, against professional 40/44, D-225). The tuned writer must improve
where the base fails, so the set is built with difficulty in view:
  - every prompt gets a score from what its packet asks of the writer (below), and a tier: easy (0-1), medium (2-3),
    hard (4+);
  - candidates per prompt follow the tier (easy 1, medium 2, hard 4): more tries where a clean reply is rarer;
  - selection fills a quota (hard >= 35% of the examples) and keeps the DPO pairs, most of which come from hard prompts.

The score is read from the SEED section (the unit the question was made from) and the question, weighted by what the
pilot showed makes the base writer fail (WEIGHTS):
  conflict      2  the seed unit is in a "notwithstanding" / "subject to" conflict the packet records
  open          2  the question names no law (open form, or a person's situation)
  long_unit     1  the seed unit runs over 3,000 characters
  prescribed    1  "as may be prescribed" / "notified": the detail lies elsewhere and must be said so
  urdu          1  the question is in Urdu script or Roman Urdu (provisional)
  proviso, quantity 0: measured, no harder; kept as features for coverage
Tiers: easy 0, medium 1-2, hard 3+. Once candidates are graded, empirical() overrides: a prompt the base writer
failed even once is hard for it.
With --graded, the pilot's grades are joined and the clean rate is printed per tier: the score is kept only if harder
tiers really are cleaner less often (a score that does not predict failure is not difficulty).
Writes DIR/difficulty.jsonl {qid, score, tier, features}.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

_QUANTITY = re.compile(r"imprisonment|\bfine\b|rupees|\b\d+\s*(?:days?|months?|years?)\b|"
                       r"\b(?:one|two|three|four|five|six|seven|ten|fourteen|thirty|sixty|ninety)\s+(?:days?|months?|years?)\b",
                       re.I)
_PRESCRIBED = re.compile(r"as may be prescribed|prescribed by rules|\bnotified\b|by notification", re.I)
_URDU = re.compile(r"[؀-ۿ]")
_ROMAN = re.compile(r"\b(?:kya|hai|hain|kaise|kyun|mera|meri|mere|qanoon|kanoon|saza|ke bare|karna|sakta|sakti)\b", re.I)
# weights from the pilot (D-233; 400 graded candidates): clean rate with the feature present vs absent --
# conflict 46% vs 70%, open 53% vs 72%, long_unit 56% vs 69%, prescribed 64% vs 70%; proviso 67% vs 69% and quantity
# 74% vs 63% do not make a prompt harder (they stay as features, for coverage, with weight 0). urdu is provisional
# (the pilot had no Urdu question): weight 1 until the coverage set's grades measure it.
# D-235: a hard family question (hard_export.py) H1-H3 starts hard on its family alone; the base grades re-fit it
WEIGHTS = {"conflict": 2, "open": 2, "long_unit": 1, "prescribed": 1, "urdu": 1, "proviso": 0, "quantity": 0,
           "hard_family": 3, "family": 1}
HARD_FAMILIES = {"H1", "H2", "H3"}
TIERS = ((3, "hard"), (1, "medium"), (0, "easy"))
CANDIDATES = {"easy": 2, "medium": 2, "hard": 2}      # owner, 3 Dec (D-257): two each; was 1 / 2 / 4 (D-233)


def empirical(clean: list[bool]) -> str | None:
    """the base writer's own verdict on a prompt it answered: a prompt it failed even once is hard for it, which is
    where training can teach something (pilot: 69 of 200 one-of-two, 29 neither)"""
    if not clean:
        return None
    return "easy" if all(clean) else "hard"


def features(row: dict, form: str | None = None, seed: str | None = None, family: str | None = None) -> dict:
    """what the SEED section asks of the writer (a packet carries ~20 units of several laws, so packet-wide features
    fire on everything: measured on pilot3, 190 of 200 came out hard), plus the question's own form and script"""
    p = row["packet"]
    items = p["items"]
    unit = next((i.get("unit_id") for i in items if i["key"] == seed), None)
    mine = [i for i in items if unit and i.get("unit_id") == unit] or [i for i in items if i["role"] == "governing"][:1]
    text = " ".join(i["text"] for i in mine)
    keys = {i["key"] for i in mine}
    q = row.get("question") or p.get("question") or ""
    return dict(
        conflict=any(c.get("prevails") in keys or c.get("over") in keys for c in p.get("conflicts") or []),
        proviso="provided that" in text.lower() or "explanation" in text.lower(),
        quantity=bool(_QUANTITY.search(text)),
        prescribed=bool(_PRESCRIBED.search(text)),
        long_unit=len(text) > 3000,
        open=form in ("open", "scenario"),
        urdu=bool(_URDU.search(q) or _ROMAN.search(q)),
        hard_family=family in HARD_FAMILIES,
        family=bool(family) and family not in HARD_FAMILIES)


def tier(score: int) -> str:
    return next(name for floor, name in TIERS if score >= floor)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", type=Path)
    ap.add_argument("--graded", type=Path)
    a = ap.parse_args()
    qs = {}
    f = a.dir / "questions.jsonl"
    if f.exists():
        qs = {json.loads(x)["qid"]: json.loads(x) for x in open(f, encoding="utf-8")}
    rows = []
    with open(a.dir / "difficulty.jsonl", "w", encoding="utf-8") as out:
        for x in open(a.dir / "prompts.jsonl", encoding="utf-8"):
            r = json.loads(x)
            q = qs.get(r["qid"], {})
            f = features(r, q.get("form"), q.get("seed_provision"), q.get("family"))
            s = sum(WEIGHTS[k] for k, v in f.items() if v)
            rows.append(dict(qid=r["qid"], score=s, tier=tier(s), features=[k for k, v in f.items() if v]))
            out.write(json.dumps(rows[-1]) + "\n")
    by = collections.Counter(r["tier"] for r in rows)
    print(json.dumps(dict(prompts=len(rows), tiers=dict(by),
                          features=dict(collections.Counter(k for r in rows for k in r["features"])))))
    if a.graded:
        g = json.loads(a.graded.read_text(encoding="utf-8"))
        clean = collections.defaultdict(list)
        for x in g:
            clean[x["qid"]].append(bool(x.get("clean")))
        t = {r["qid"]: r for r in rows}
        for name in ("easy", "medium", "hard"):
            sel = [q for q in clean if t.get(q, {}).get("tier") == name]
            cand = [c for q in sel for c in clean[q]]
            if sel:
                print(f"{name:6s} prompts {len(sel):4d}  clean candidates {sum(cand)}/{len(cand)} "
                      f"({sum(cand)/len(cand):.0%})  prompts with a clean one {sum(any(clean[q]) for q in sel)}/{len(sel)}")
        for feat in sorted({k for r in rows for k in r["features"]}):
            on = [c for q in clean if feat in t.get(q, {}).get("features", []) for c in clean[q]]
            off = [c for q in clean if q in t and feat not in t[q]["features"] for c in clean[q]]
            if on and off:
                print(f"  {feat:11s} clean when present {sum(on)/len(on):.0%} (n={len(on)})  absent {sum(off)/len(off):.0%}")
        # the base writer's own verdict: failed at least once = hard for the model, whatever the evidence looks like
        mixed = sum(1 for q in clean if any(clean[q]) and not all(clean[q]))
        print(f"base writer: both clean {sum(all(v) for v in clean.values())}, one of two {mixed}, "
              f"neither {sum(not any(v) for v in clean.values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
