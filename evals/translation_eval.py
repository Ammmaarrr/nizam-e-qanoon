"""translation_eval.py TRANSLATIONS.json OUT.json : the Urdu-helper candidates judged by what they are for (D-213).

The helper turns an Urdu or Roman Urdu question into English for the writer and retrieval. So each model's English
for the dev split's Urdu golden questions (tools/kaggle/translate_kernel.py) is searched by L3's hybrid candidates
(CPU profile, the case's jurisdiction and date), and scored on the case's gold units: recall@10, recall@50, MRR@10.
Two baselines on the same cases:
  original   the Urdu question as asked (what retrieval serves today, D-109)
  reference  the case's English intended meaning (a translator's ceiling)
Also a meaning check: the share of the reference's content words (4+ letters) the translation keeps.
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))

from lexical_benchmark import HybridSearch, cases  # noqa: E402
from nizam.storage.db import connect  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402

STOP = {"what", "does", "with", "that", "this", "from", "have", "under", "about", "which", "there", "their", "where",
        "when", "will", "would", "should", "could", "into", "they", "them", "your", "mine", "been", "being"}


def words(t: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", (t or "").lower()) if w not in STOP}


def main() -> int:
    tr = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    rows = {d["caseId"]: (d, u) for d, u in cases("dev") if d["stratum"] == "urdu"}
    systems = {"original": {k: d["question"]["text"] for k, (d, _) in rows.items()},
               "reference": {k: d["question"].get("intendedMeaning") or "" for k, (d, _) in rows.items()}}
    systems.update({m: t for m, t in tr.items()})
    hyb = HybridSearch()
    out = {}
    with connect() as conn, conn.cursor() as cur:
        for name, texts in systems.items():
            per = []
            for cid, (d, units) in rows.items():
                q = texts.get(cid)
                if not q:
                    per.append(dict(case=cid, recall10=0.0, recall50=0.0, mrr10=0.0, kept=0.0, empty=True))
                    continue
                j = d["scope"]["jurisdiction"]
                f = Filters(as_of=date.fromisoformat(d["scope"]["asOf"]),
                            jurisdictions=("fed",) if j in ("fed", "foreign") else (j, "fed"))
                got = hyb.search(q, f, 50)
                cur.execute("SELECT id::text, path::text FROM provision WHERE id = ANY(%s::uuid[])",
                            ([c.provision_id for c in got],))
                paths = dict(cur.fetchall())
                ranked = [paths.get(c.provision_id, "") for c in got]
                gold = [u["path"] for u in units]
                ranks = [next((r for r, p in enumerate(ranked, 1) if p == g or p.startswith(g + ".")), None)
                         for g in gold]
                first = min((r for r in ranks if r), default=None)
                ref = words(d["question"].get("intendedMeaning"))
                per.append(dict(case=cid, script=d["question"].get("script"), text=q,
                                recall10=sum(1 for r in ranks if r and r <= 10) / len(gold),
                                recall50=sum(1 for r in ranks if r) / len(gold),
                                mrr10=1 / first if first and first <= 10 else 0.0,
                                kept=len(words(q) & ref) / max(1, len(ref))))
            def avg(k, script=None):
                xs = [r[k] for r in per if script is None or r.get("script") == script]
                return round(statistics.mean(xs), 3) if xs else None
            out[name] = dict(cases=len(per), recall10=avg("recall10"), recall50=avg("recall50"), mrr10=avg("mrr10"),
                             meaning_kept=avg("kept"), recall50_urdu_script=avg("recall50", "arabic"),
                             recall50_roman=avg("recall50", "roman_urdu"), per_case=per)
            print(name, {k: v for k, v in out[name].items() if k != "per_case"}, flush=True)
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
