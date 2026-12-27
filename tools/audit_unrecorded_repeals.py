"""Report laws served as current that another released text may record as repealed or expired (report-only).

Found 27 Dec 2026 (D-422, the Sindh eviction answer of 24 Dec): four rent laws were served as current in Sindh. Two had
been missed by the repeal recorders because the clause that ends them is garbled OCR, sits in a Schedule, or prints no
number (the West Pakistan Urban Rent Restriction Ordinance, 1959 s.21(1)(iv) on the Sind Rent Restriction Act, 1952),
or because the repeal is printed only as a note in the official print of the law itself (the Karachi Rent Restriction
Act, 1953: "repealed in its application to areas other than Cantonment areas ... (with effect from the 1st July,
1963)"), which no recorder reads.

The recorders (record_statutory_repeals, record_territorial_repeals, D-420's expiry rows) assert only what they can
prove from clean text. This report looks wider and asserts nothing; every candidate is read by a person before
anything is recorded (tools/evidence/*.sql). Two passes:

  A. clause pass: a released provision of ANOTHER law (with its child provisions, as a repeal list prints its titles
     in clauses under the verb) that speaks of repeal, expiry or ceasing to have effect, and names a current law's
     title and year. Title and text are folded with record_statutory_repeals.norm (case, punctuation, 'Sind' ->
     'Sindh'); the year must follow the title within 40 characters. A pair already linked by a standing statutory,
     territorial or provision repeal, or a supersession, is not reported.
  B. note pass: the first three pages of a current law's OWN text (footnotes included) printing that it "has been
     repealed", is "repealed in its application ...", or similar.

    python tools/audit_unrecorded_repeals.py --out DIR     # writes candidates.json and candidates.md to DIR
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from record_statutory_repeals import norm, title_key  # noqa: E402

# the words a provision uses when it ends another law
ENDS = re.compile(r"repeal|ceas\w* to (?:have effect|be in force|operate)|expir|shall not (?:apply|extend)|"
                  r"cease to apply|stand[s]? (?:repealed|omitted)", re.I)
# a law's own print noting its end (pass B)
NOTE = re.compile(r"(?:has|have|had)\s+been\s+repealed|stands?\s+repealed|repealed\s+(?:in\s+(?:its|their)\s+"
                  r"application|so\s+far\s+as|to\s+the\s+extent|except|outside|w\.?\s*e\.?\s*f|with\s+effect)|"
                  r"\b(?:rep\.|repealed)\s+(?:by|vide)\b|ceased\s+to\s+have\s+effect|has\s+expired|has\s+lapsed",
                  re.I)

# mv_instrument_serving, not v_instrument_currency: the view recomputes every law's currency on each read (10 min)
CURRENT = """
SELECT s.instrument_id::text, s.document_id, s.jurisdiction::text, s.instrument_year, s.instrument_title,
       s.currency_reason, s.territory_reach
  FROM mv_instrument_serving s
 WHERE s.currency IN ('current', 'current_unverified') AND s.instrument_year IS NOT NULL"""

# every released provision whose own text speaks of ending a law, with its descendants (a list's clauses)
ENDING_UNITS = """
WITH hit AS (
  SELECT p.id, p.instrument_id, p.path
    FROM provision p
    JOIN provision_version v ON v.provision_id = p.id AND upper_inf(v.validity)
    JOIN v_release_instrument i ON i.id = p.instrument_id
   WHERE p.is_active AND v.text_en ~* %s)
SELECT h.id::text, h.instrument_id::text, string_agg(coalesce(v2.text_en, ''), ' ' ORDER BY d.path)
  FROM hit h
  JOIN provision d ON d.instrument_id = h.instrument_id AND d.is_active AND d.path <@ h.path
  JOIN provision_version v2 ON v2.provision_id = d.id AND upper_inf(v2.validity)
 GROUP BY h.id, h.instrument_id"""

LINKED = """
SELECT repealed_instrument_id::text, repealing_instrument_id::text FROM v_statutory_repeal_current
UNION SELECT repealed_instrument_id::text, repealing_instrument_id::text FROM v_territorial_repeal_current
UNION SELECT superseded_instrument_id::text, superseding_instrument_id::text FROM v_instrument_supersession_current"""

# pass B reads the law's own first pages, footnotes included (text_block of the released document)
NOTES = """
SELECT s.instrument_id::text, tb.page_no, tb.text
  FROM mv_instrument_serving s
  JOIN document d ON d.id = s.document_id AND d.is_active
  JOIN text_block tb ON tb.document_id = d.id AND tb.page_no <= 3
 WHERE s.currency IN ('current', 'current_unverified') AND tb.text ~* %s"""


def window(folded: str, key: str, year: int) -> str | None:
    """The folded text around the first place `key` is followed by `year` within 40 characters, or None."""
    for m in re.finditer(re.escape(key), folded):
        tail = folded[m.end():m.end() + 40]
        if re.search(rf"\b{year}\b", tail):
            return folded[max(0, m.start() - 160):m.end() + 160]
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    from nizam.storage.db import connect
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SET statement_timeout = 0")
        cur.execute(CURRENT)
        laws = cur.fetchall()
        cur.execute(ENDING_UNITS, (ENDS.pattern,))
        units = cur.fetchall()
        cur.execute(LINKED)
        linked = {(x, y) for x, y in cur.fetchall()}
        cur.execute(NOTES, (NOTE.pattern,))
        notes = cur.fetchall()
        cur.execute("SELECT id::text, document_id, year, coalesce(display_title, short_title) FROM v_release_instrument")
        meta = {r[0]: r[1:] for r in cur.fetchall()}

    by_year = collections.defaultdict(list)         # year -> (folded title, current law); a title is looked for
    for iid, doc, jur, year, title, reason, reach in laws:   # only before a year the text prints
        k = title_key(title)
        if len(k.split()) >= 2:
            by_year[int(year)].append((k, (iid, doc, jur, year, title, reason, reach)))
    print(f"{len(laws)} current laws; {len(units)} ending units; {len(notes)} note blocks", flush=True)

    found = []
    for uid, rid, text in units:
        folded = norm(text)
        if not folded:
            continue
        rdoc, ryear, rtitle = meta.get(rid, (None, None, None))
        for ym in re.finditer(r"\b(1[89]\d\d|20\d\d)\b", folded):
            before = folded[max(0, ym.start() - 200):ym.start()]
            for k, (iid, doc, jur, year, title, reason, reach) in by_year.get(int(ym.group(1)), ()):
                at = before.rfind(k)
                if at < 0 or len(before) - (at + len(k)) > 40:
                    continue
                if iid == rid or (iid, rid) in linked or (ryear is not None and ryear < year):
                    continue
                ctx = window(folded, k, year)
                if ctx is None or not ENDS.search(ctx):
                    continue
                if re.search(rf"{re.escape(k)} {year} (?:amendment|\(amendment)", folded):
                    continue
                found.append({"pass": "clause", "law_document": doc, "law": title, "law_year": year,
                              "jurisdiction": jur, "reason": reason, "reach": reach, "by_document": rdoc,
                              "by": rtitle, "by_year": ryear, "unit": uid, "context": ctx})
    for iid, page, text in notes:
        doc, year, title = meta.get(iid, (None, None, None))
        m = NOTE.search(text)
        found.append({"pass": "note", "law_document": doc, "law": title, "law_year": year, "page": page,
                      "context": " ".join(text[max(0, m.start() - 200):m.end() + 200].split()) if m else ""})

    seen, rows = set(), []
    for f in found:                                  # one row per (law, recording text, pass)
        key = (f["law_document"], f.get("by_document"), f["pass"], f.get("context", "")[:80])
        if key not in seen:
            seen.add(key)
            rows.append(f)
    rows.sort(key=lambda r: (r["pass"], r["law_year"] or 0, r["law"] or ""))
    (out / "candidates.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    with (out / "candidates.md").open("w", encoding="utf-8") as f:
        for r in rows:
            by = f" — by doc {r['by_document']} {r['by']}" if r["pass"] == "clause" else f" — own print p.{r['page']}"
            f.write(f"- [{r['pass']}] doc {r['law_document']} {r['law']}{by}\n  {r['context']}\n")
    counts = collections.Counter(r["pass"] for r in rows)
    print(f"candidates: {dict(counts)}; laws: {len({r['law_document'] for r in rows})} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
