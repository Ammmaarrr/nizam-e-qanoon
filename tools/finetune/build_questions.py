"""build_questions.py OUT [--n 3000] : training questions from the corpus (D-207), never from the golden sets.

Questions are made from released, current sections with a heading, in a fixed sample (md5 of the provision id),
spread over the places held. A section that is a gold unit of any golden case (sets 1-10, dev and test), or lies
inside one or contains one, is never a seed: training must not see the exam (docs/10). Three forms, as people ask:
  punishment / penalty headings   "What is the punishment for <offence>?"
  any other heading               "What does the law say about <heading>?" (citizen) or "... under the <law>?"
  a lookup, one in ten            "What does section <n> of the <law> provide?"
Writes OUT/questions.jsonl: {qid, question, jurisdiction, seed_provision, form}.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.storage.db import connect  # noqa: E402

SKIP = re.compile(r"(?i)^(short title|definitions?|interpretation|repeal|omitted|\[?omitted\]?|savings?|"
                  r"power to make rules|rules|regulations|commencement|extent|application)\b")
PER_PLACE = {"fed": 0.40, "punjab": 0.15, "sindh": 0.15, "kp": 0.12, "balochistan": 0.08, "ict": 0.04, "ajk": 0.04,
             "gb": 0.02}


def gold_paths() -> set[str]:
    paths = set()
    for f in glob.glob(str(ROOT / "evals/golden/golden-pk-v1-set*.draft.jsonl")):
        for line in open(f, encoding="utf-8"):
            d = json.loads(line)
            for u in (d.get("retrievalGold") or {}).get("necessaryUnits") or []:
                paths.add(u["path"])
            for u in (d.get("retrievalGold") or {}).get("relevantUnits") or []:
                paths.add(u["path"])
    return paths


def near_gold(path: str, gold: set[str]) -> bool:
    return any(path == g or path.startswith(g + ".") or g.startswith(path + ".") for g in gold)


def question(heading: str, label: str, title: str, pid: str) -> tuple[str, str]:
    h = " ".join(heading.strip().rstrip(".:").split())
    roll = int(hashlib.md5(pid.encode()).hexdigest(), 16)
    m = re.match(r"(?i)^(punishment|penalty)\s+for\s+(.+)$", h)
    if roll % 10 == 0:
        return f"What does section {label} of the {title} provide?", "lookup"
    if m:
        return f"What is the {m.group(1).lower()} for {m.group(2)}?", "punishment"
    if roll % 2:
        return f"What does the law say about {h[0].lower() + h[1:]}?", "citizen"
    return f"What does the {title} say about {h[0].lower() + h[1:]}?", "professional"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--n", type=int, default=3000)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    gold = gold_paths()
    rows, excluded = [], 0
    with connect() as c, c.cursor() as cur:
        for place, share in PER_PLACE.items():
            want = max(1, round(a.n * share))
            cur.execute("""
                SELECT p.id::text, p.path::text, p.label, p.heading, coalesce(i.short_title, i.display_title)
                  FROM v_release_provision p JOIN v_release_instrument i ON i.id = p.instrument_id
                  JOIN mv_instrument_serving s ON s.instrument_id = i.id
                 WHERE i.duplicate_of IS NULL AND i.jurisdiction = %s AND s.currency = 'current'
                   AND coalesce(i.text_language, 'en') = 'en' AND p.kind = 'section' AND p.heading IS NOT NULL
                   AND length(p.heading) BETWEEN 6 AND 120
                 ORDER BY md5(p.id::text) LIMIT %s""", (place, want * 4))
            got = 0
            for pid, path, label, heading, title in cur.fetchall():
                if got >= want:
                    break
                if SKIP.match(heading or "") or not title:
                    continue
                if near_gold(path, gold):
                    excluded += 1
                    continue
                title = re.sub(r"\s*\(.*?(repeal|under review).*?\)\s*", " ", title, flags=re.I).strip()
                q, form = question(heading, label, title, pid)
                rows.append(dict(qid=f"tq-{len(rows) + 1:05d}", question=q, jurisdiction=place, seed_provision=pid,
                                 form=form))
                got += 1
    with open(a.out / "questions.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    forms = {}
    for r in rows:
        forms[r["form"]] = forms.get(r["form"], 0) + 1
    print(json.dumps(dict(questions=len(rows), excluded_near_gold=excluded, gold_paths=len(gold), forms=forms,
                          places={p: sum(r["jurisdiction"] == p for r in rows) for p in PER_PLACE})))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
