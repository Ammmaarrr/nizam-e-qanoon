"""text_quality.py [--out DIR] : a garbled-text score for every released provision, and the laws to repair first
(D-240). Read-only on the database.

WHY. Two of the three end-to-end refusals of 2 Dec 2026 (D-239) were the law's own text, not the writer: a Tesseract
reading ('must cnsure ... arée aged 1&8') and a Gazette scan's own poor text layer ('Pro-Chancelior ... pestonie'). The
checker rightly refuses a quote the record does not hold, so a garbled provision can never be quoted, and the search
reads garbled words too. Nothing measured how much of the corpus is like that.

THE SCORE. A word is known when it appears in at least MIN_LAWS released laws whose document is a clean text layer
(lane E2, printable ratio >= 0.999). A provision's score is the share of its words (letters only, three or more,
lower-cased; a word broken at a line-end hyphen is joined first) that are not known. A provision is GARBLED when it has
at least MIN_WORDS words and a score of at least GARBLED. The threshold flags a reading, it is not a verdict: names and
rare legal words are unknown too, which is why a law is ranked by how many of its provisions are garbled, never by one.
Two more flags, by pattern: a Gazette running head inside a provision's text, and a mirrored or reversed page (score of
at least MIRRORED).

THE RANK. garbled provisions x (1 + ln(1 + laws citing the law + judgment references to it)): a garbled law that the
statute book and the courts rely on comes first. Each row also says whether the law is served (an as-made text behind
its consolidated twin is not, D-029) and its extraction lane.

OUTPUT. DIR/garble-register.csv (one row per law with at least one garbled provision), DIR/garble-summary.json (the
counts and thresholds), DIR/garble-units.csv (every garbled provision with its score and first words).
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MIN_LAWS = 3          # a word is known when this many clean laws use it
MIN_WORDS = 8         # a provision this short is not scored (a heading, a label)
GARBLED = 0.15        # share of unknown words at which a provision is flagged
MIRRORED = 0.60       # share of unknown words at which a provision reads as a mirrored or reversed page
WORD = re.compile(r"[a-z]{3,}")
HYPHEN_BREAK = re.compile(r"([a-z])-\s*\n\s*([a-z])")
RUNNING_HEAD = re.compile(r"GAZETTE\s+OF\s+PAKISTAN|GOVT\.?\s+GAZETTE|GOVERNMENT\s+GAZETTE\s*,?\s+EXT", re.I)


def words(text: str) -> list[str]:
    t = HYPHEN_BREAK.sub(r"\1\2", (text or "").lower())
    return WORD.findall(t)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "docs/text-quality")
    a = ap.parse_args()
    from nizam.storage.db import connect
    a.out.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        # 1. the known words: their spread over clean laws
        spread: collections.Counter = collections.Counter()
        with conn.cursor(name="vocab") as cur:
            cur.itersize = 20000
            cur.execute("""
                SELECT i.id, pv.text_en
                  FROM v_release_instrument i
                  JOIN document d ON d.id = i.document_id AND d.lane = 'E2' AND d.printable_ratio >= 0.999
                  JOIN provision p ON p.instrument_id = i.id AND p.is_active
                  JOIN provision_version pv ON pv.provision_id = p.id AND upper_inf(pv.validity)
                 ORDER BY i.id""")
            law, seen = None, set()
            for inst, text in cur:
                if inst != law:
                    spread.update(seen)
                    law, seen = inst, set()
                seen.update(words(text))
            spread.update(seen)
        known = {w for w, n in spread.items() if n >= MIN_LAWS}
        print(f"known words: {len(known)} (of {len(spread)} seen in clean laws)", flush=True)

        # 2. every released provision scored
        with conn.cursor() as cur:
            cur.execute("""SELECT dst_instrument_id::text, count(*) FROM judgment_statute_reference
                            WHERE dst_instrument_id IS NOT NULL GROUP BY 1""")
            judg = dict(cur.fetchall())
            cur.execute("""SELECT i.id::text, coalesce(sum(c.cited_by_laws), 0)
                             FROM v_release_instrument i LEFT JOIN law_citation_count c
                               ON c.document_id = i.document_id AND c.expression_ordinal = i.expression_ordinal
                            GROUP BY 1""")
            cited = dict(cur.fetchall())
            cur.execute("""SELECT i.id::text, i.document_id, i.jurisdiction::text, i.kind::text, i.year,
                                  coalesce(nullif(x.display_title, ''), x.short_title), d.lane, d.printable_ratio,
                                  s.currency, EXISTS (SELECT 1 FROM v_consolidated_twin_current t
                                                       WHERE t.as_made_observation_id = i.source_observation_id
                                                         AND t.as_made_expression_ordinal = i.expression_ordinal)
                             FROM v_release_instrument i JOIN instrument x ON x.id = i.id
                             JOIN document d ON d.id = i.document_id
                             LEFT JOIN mv_instrument_serving s ON s.instrument_id = i.id""")
            laws = {r[0]: r for r in cur.fetchall()}
        per_law: dict = collections.defaultdict(lambda: collections.Counter())
        max_score: dict = collections.defaultdict(float)
        units_out = []
        totals = collections.Counter()
        with conn.cursor(name="units") as cur:
            cur.itersize = 20000
            cur.execute("""
                SELECT i.id::text, p.id::text, p.path::text, p.kind::text, pv.text_en
                  FROM v_release_instrument i
                  JOIN provision p ON p.instrument_id = i.id AND p.is_active
                  JOIN provision_version pv ON pv.provision_id = p.id AND upper_inf(pv.validity)""")
            for inst, pid, path, kind, text in cur:
                totals["provisions"] += 1
                c = per_law[inst]
                c["provisions"] += 1
                head = bool(text and RUNNING_HEAD.search(text))
                if head:
                    c["running_head"] += 1
                    totals["running_head"] += 1
                w = words(text)
                if len(w) < MIN_WORDS:
                    continue
                c["scored"] += 1
                totals["scored"] += 1
                unk = sum(1 for x in w if x not in known)
                score = unk / len(w)
                max_score[inst] = max(max_score[inst], score)
                if score >= GARBLED:
                    c["garbled"] += 1
                    totals["garbled"] += 1
                    if score >= MIRRORED:
                        c["mirrored"] += 1
                        totals["mirrored"] += 1
                    units_out.append((inst, pid, path, kind, round(score, 3), len(w),
                                      " ".join(x for x in w if x not in known)[:120],
                                      re.sub(r"\s+", " ", text or "")[:160]))
    rows = []
    for inst, c in per_law.items():
        if not (c["garbled"] or c["running_head"]):
            continue
        L = laws.get(inst)
        if L is None:
            continue
        reliance = int(cited.get(inst, 0)) + int(judg.get(inst, 0))
        rank = c["garbled"] * (1 + math.log1p(reliance))
        rows.append(dict(rank=round(rank, 2), document_id=L[1], title=L[5], jurisdiction=L[2], kind=L[3], year=L[4],
                         lane=L[6], printable_ratio=L[7], currency=L[8], served=not L[9],
                         provisions=c["provisions"], scored=c["scored"], garbled=c["garbled"],
                         garbled_share=round(c["garbled"] / max(c["scored"], 1), 3), mirrored=c["mirrored"],
                         running_head_units=c["running_head"], max_score=round(max_score[inst], 3),
                         laws_citing=int(cited.get(inst, 0)), judgment_refs=int(judg.get(inst, 0)),
                         instrument_id=inst))
    rows.sort(key=lambda r: (not r["served"], -r["rank"], r["document_id"]))
    with open(a.out / "garble-register.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else ["rank"])
        wr.writeheader()
        wr.writerows(rows)
    with open(a.out / "garble-units.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["instrument_id", "provision_id", "path", "kind", "score", "words", "unknown_words", "text_start"])
        wr.writerows(sorted(units_out, key=lambda u: -u[4]))
    by_lane = collections.Counter()
    for r in rows:
        if r["garbled"]:
            by_lane[r["lane"]] += 1
    summary = {"thresholds": {"min_laws_known": MIN_LAWS, "min_words": MIN_WORDS, "garbled": GARBLED,
                              "mirrored": MIRRORED},
               "known_words": len(known), "provisions": totals["provisions"], "scored": totals["scored"],
               "garbled_provisions": totals["garbled"], "mirrored_provisions": totals["mirrored"],
               "running_head_provisions": totals["running_head"],
               "laws_with_garbled": sum(1 for r in rows if r["garbled"]),
               "served_laws_with_garbled": sum(1 for r in rows if r["garbled"] and r["served"]),
               "laws_with_garbled_by_lane": dict(by_lane),
               "laws_with_running_head_units": sum(1 for r in rows if r["running_head_units"]),
               "top_20": [{k: r[k] for k in ("document_id", "title", "lane", "garbled", "scored", "laws_citing",
                                             "judgment_refs", "served")} for r in rows[:20]]}
    (a.out / "garble-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "top_20"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
