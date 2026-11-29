"""exact_citation_probe.py : the exact-citation rule (D-191) on invented lookups built from the corpus, since no golden
question is a bare citation. Five codes, 8 units each (a fixed sample: md5 order of the unit id), four phrasings each.
Per lookup: did the calibrated gate pass it (p >= tau), does it pass now, and is a pass correct (the bundle's cited
unit has the asked label, in a copy of the asked law). Asserts nothing; reports the numbers (D-191's table)."""
from __future__ import annotations

import collections
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.retrieval import gate as G  # noqa: E402
from nizam.storage.db import connect  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402

LAWS = {   # document id of the law asked about -> (how it is written, every held copy's document id, printed word)
    4441: ("PPC", (4441,), "section"),
    4501: ("CrPC", (4501, 9321), "section"),
    4463: ("CPC", (4463, 9642), "section"),
    4166: ("QSO", (4166, 8636), "article"),
    4419: ("Constitution", (4419, 4434), "article"),
}
# the QSO's and the Constitution's Articles are stored as kind 'section' (the printed word is Article)
STORED_KIND = "section"
PHRASES = {"section": ("s.{l} {a}", "section {l} {a}", "{l} {a}", "{a} {l}"),
           "article": ("Art. {l} {a}", "Article {l} of the {a}", "Article {l} {a}", "{a} Article {l}")}
F = Filters(as_of=date(2026, 11, 29), jurisdictions=("fed",))


def main() -> int:
    rows = []
    with connect() as c, c.cursor() as cur:
        for doc, (alias, copies, kind) in LAWS.items():
            cur.execute("""SELECT p.label FROM v_release_provision p JOIN v_release_instrument i ON i.id = p.instrument_id
                            WHERE i.document_id = %s AND i.duplicate_of IS NULL AND p.kind = %s
                              AND p.label ~ '^[0-9]+[A-Z]?$' AND p.heading IS NOT NULL AND p.heading !~* 'omitted|repealed'
                            ORDER BY md5(p.id::text) LIMIT 8""", (doc, STORED_KIND))
            for (label,) in cur.fetchall():
                for ph in PHRASES[kind]:
                    q = ph.format(l=label, a=alias)
                    out = G.retrieve(q, F, assemble=False)
                    g = out.gate
                    before = g.get("p") is not None and g["p"] >= g["tau"]
                    passed = isinstance(out, G.GroundingContext)
                    correct = None
                    if passed:
                        cited = [i.unit_id for i in out.items if i.via_citation] or [out.items[0].unit_id]
                        cur.execute("""SELECT p.label, i.document_id FROM provision p JOIN instrument i ON i.id = p.instrument_id
                                        WHERE p.id = ANY(%s::uuid[])""", (cited,))
                        got = cur.fetchall()
                        correct = bool(got) and all(lab == label and d in copies for lab, d in got)
                    rows.append(dict(law=alias, label=label, q=q, before=before, after=passed, rule=g.get("rule"),
                                     correct=correct, p=g.get("p")))
    by = collections.defaultdict(lambda: collections.Counter())
    for r in rows:
        k = by[r["law"]]
        k["n"] += 1; k["before"] += r["before"]; k["after"] += r["after"]; k["rule"] += r["rule"] == "exact_citation"
        k["wrong"] += r["after"] and r["correct"] is False
    total = collections.Counter()
    for k in by.values():
        total.update(k)
    print(json.dumps(dict(by_law={k: dict(v) for k, v in by.items()}, total=dict(total)), indent=1))
    for r in rows:
        if r["after"] and r["correct"] is False:
            print("  WRONG", r)
    (ROOT / "evals/results/exact-citation-probe-2026-11-29.json").write_text(
        json.dumps(dict(total=dict(total), by_law={k: dict(v) for k, v in by.items()}, rows=rows), indent=1),
        encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
