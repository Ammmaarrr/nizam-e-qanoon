"""text_quality.py [--out DIR] : a misread-text score for every released provision, and the laws to repair first
(D-240, method /2). Read-only on the database.

WHY. Two of the three end-to-end refusals of 2 Dec 2026 (D-239) were the law's own text, not the writer: a Tesseract
reading ('must cnsure ... arée aged 1&8') and a Gazette scan's own poor text layer ('Pro-Chancelior ... pestonie'). The
checker rightly refuses a quote the record does not hold, so a misread provision can never be quoted, and the search
reads misread words too. Nothing measured how much of the corpus is like that.

THE SCORE (/2). Method /1 flagged a provision by its share of UNKNOWN words; read against the laws the courts rely on most
it flagged correct rare words ('labia majora', 'promisors', 'plebiscite', a drug schedule's chemical names). /2 counts
MISREADS instead: a word that clean laws do not use (lane E2, printable ratio >= 0.999; known = in 2 clean laws or 3 times
in them) AND that is a near miss of a common clean word (used 100+ times): one edit for a word of up to 5 letters, two
above ('cnsure' ensure, 'sholl' shall, 'lhe' the, 'chancelior' chancellor). A correct rare word is seldom one letter from
a common one; a misread is. Two more signals: a word split by a space ('emo lument', 'univer sity': two fragments that
join into a known word), and a page reversed or mirrored (most words unknown).

A provision of at least MIN_WORDS words is MISREAD when it holds at least 2 misreads and they are at least 6% of its
words, or REVERSED when at least 60% of its words are unknown. A Gazette running head inside its text is flagged apart.

THE RANK. misread provisions x (1 + ln(1 + laws citing the law + judgment references to it)), served laws first.

OUTPUT. DIR/garble-register.csv (one row per law with a misread provision or a running head), DIR/garble-summary.json,
DIR/garble-units.csv (every misread provision: score, misreads with their likely word, first words).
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

METHOD = "nizam.text_quality/2"
KNOWN_LAWS, KNOWN_FREQ = 2, 3      # a word clean laws use: in this many laws, or this many times
COMMON = 100                       # a near-miss target: a clean word used this often
MIN_WORDS = 8
MIN_MISREADS, MIN_SHARE = 2, 0.06
REVERSED = 0.60
WORD = re.compile(r"[a-z]{3,}")
TOKEN = re.compile(r"[a-z]+")
HYPHEN_BREAK = re.compile(r"([a-z])-\s*\n\s*([a-z])")
RUNNING_HEAD = re.compile(r"GAZETTE\s+OF\s+PAKISTAN|GOVT\.?\s+GAZETTE|GOVERNMENT\s+GAZETTE\s*,?\s+EXT", re.I)


def norm(text: str) -> str:
    return HYPHEN_BREAK.sub(r"\1\2", (text or "").lower())


def words(text: str) -> list[str]:
    return WORD.findall(norm(text))


def deletes(w: str, d: int) -> set[str]:
    out, frontier = {w}, {w}
    for _ in range(d):
        frontier = {x[:i] + x[i + 1:] for x in frontier for i in range(len(x))}
        out |= frontier
    return out


def lev(a: str, b: str, cap: int) -> int:
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
        prev = cur
    return prev[-1]


class Lexicon:
    def __init__(self, spread: collections.Counter, freq: collections.Counter):
        self.known = {w for w in freq if spread[w] >= KNOWN_LAWS or freq[w] >= KNOWN_FREQ}
        self.common = {w for w, n in freq.items() if n >= COMMON}
        self.index: dict[str, set[str]] = collections.defaultdict(set)
        for w in self.common:
            for x in deletes(w, 2 if len(w) > 5 else 1):
                self.index[x].add(w)
        self.cache: dict[str, str | None] = {}

    def near(self, t: str) -> str | None:
        """the common word a misread most likely is, or None"""
        if t in self.cache:
            return self.cache[t]
        cap = 2 if len(t) > 5 else 1
        best = None
        for x in deletes(t, cap):
            for w in self.index.get(x, ()):
                if w != t and lev(t, w, cap) <= cap and (best is None or len(w) > len(best)):
                    best = w
        self.cache[t] = best
        return best


def scan(text: str, lex: Lexicon) -> tuple[int, int, int, list[str]]:
    """(words, unknown, misreads, examples)"""
    t = norm(text)
    toks = TOKEN.findall(t)
    w = [x for x in toks if len(x) >= 3]
    unk = [x for x in w if x not in lex.known]
    mis, ex = 0, []
    for x in unk:
        n = lex.near(x)
        if n:
            mis += 1
            if len(ex) < 8:
                ex.append(f"{x}>{n}")
    for a, b in zip(toks, toks[1:]):       # a word split by a space: BOTH fragments non-words, the join a common word
        # ('univer sity', 'emo lument'); 'shall be' or 'of this' never count, though some texts print 'shallbe'
        if (len(a) >= 2 and len(b) >= 2 and a not in lex.known and b not in lex.known
                and a not in lex.common and b not in lex.common and (a + b) in lex.common and len(a + b) >= 6):
            mis += 1
            if len(ex) < 8:
                ex.append(f"{a} {b}>{a + b}")
    return len(w), len(unk), mis, ex


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "docs/text-quality")
    a = ap.parse_args()
    from nizam.storage.db import connect
    a.out.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        spread: collections.Counter = collections.Counter()
        freq: collections.Counter = collections.Counter()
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
                ws = words(text)
                freq.update(ws)
                seen.update(ws)
            spread.update(seen)
        lex = Lexicon(spread, freq)
        print(f"known words {len(lex.known)}, common words {len(lex.common)}", flush=True)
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
                                  s.currency, s.instrument_id IS NOT NULL
                             FROM v_release_instrument i JOIN instrument x ON x.id = i.id
                             JOIN document d ON d.id = i.document_id
                             LEFT JOIN mv_instrument_serving s ON s.instrument_id = i.id""")
            laws = {r[0]: r for r in cur.fetchall()}
        per_law: dict = collections.defaultdict(collections.Counter)
        units_out, totals = [], collections.Counter()
        with conn.cursor(name="units") as cur:
            cur.itersize = 20000
            cur.execute("""
                SELECT i.id::text, p.id::text, p.path::text, p.kind::text, p.first_page, pv.text_en
                  FROM v_release_instrument i
                  JOIN provision p ON p.instrument_id = i.id AND p.is_active
                  JOIN provision_version pv ON pv.provision_id = p.id AND upper_inf(pv.validity)""")
            for inst, pid, path, kind, page, text in cur:
                totals["provisions"] += 1
                c = per_law[inst]
                c["provisions"] += 1
                if text and RUNNING_HEAD.search(text):
                    c["running_head"] += 1
                    totals["running_head"] += 1
                n, unk, mis, ex = scan(text, lex)
                if n < MIN_WORDS:
                    continue
                c["scored"] += 1
                totals["scored"] += 1
                reversed_ = unk / n >= REVERSED
                if reversed_ or (mis >= MIN_MISREADS and mis / n >= MIN_SHARE):
                    c["misread"] += 1
                    totals["misread"] += 1
                    if reversed_:
                        c["reversed"] += 1
                        totals["reversed"] += 1
                    units_out.append((inst, laws.get(inst, [None, None])[1], pid, path, kind, page,
                                      round(mis / n, 3), round(unk / n, 3), n, " ".join(ex),
                                      re.sub(r"\s+", " ", text or "")[:160]))
    rows = []
    for inst, c in per_law.items():
        L = laws.get(inst)
        if L is None or not (c["misread"] or c["running_head"]):
            continue
        reliance = int(cited.get(inst, 0)) + int(judg.get(inst, 0))
        rows.append(dict(rank=round(c["misread"] * (1 + math.log1p(reliance)), 2), document_id=L[1], title=L[5],
                         jurisdiction=L[2], kind=L[3], year=L[4], lane=L[6], printable_ratio=L[7], currency=L[8],
                         served=bool(L[9]), provisions=c["provisions"], scored=c["scored"], misread=c["misread"],
                         misread_share=round(c["misread"] / max(c["scored"], 1), 3), reversed=c["reversed"],
                         running_head_units=c["running_head"], laws_citing=int(cited.get(inst, 0)),
                         judgment_refs=int(judg.get(inst, 0)), instrument_id=inst))
    rows.sort(key=lambda r: (not r["served"], -r["rank"], r["document_id"]))
    with open(a.out / "garble-register.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    with open(a.out / "garble-units.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["instrument_id", "document_id", "provision_id", "path", "kind", "first_page", "misread_share",
                     "unknown_share", "words", "misreads", "text_start"])
        wr.writerows(sorted(units_out, key=lambda u: (u[1] or 0, u[5] or 0)))
    by_lane = collections.Counter(r["lane"] for r in rows if r["misread"])
    summary = {"method": METHOD,
               "thresholds": {"known": f"{KNOWN_LAWS} clean laws or {KNOWN_FREQ} uses", "common": COMMON,
                              "min_words": MIN_WORDS, "misreads": MIN_MISREADS, "share": MIN_SHARE,
                              "reversed": REVERSED},
               "known_words": len(lex.known), "common_words": len(lex.common),
               "provisions": totals["provisions"], "scored": totals["scored"],
               "misread_provisions": totals["misread"], "reversed_provisions": totals["reversed"],
               "running_head_provisions": totals["running_head"],
               "laws_with_misread": sum(1 for r in rows if r["misread"]),
               "served_laws_with_misread": sum(1 for r in rows if r["misread"] and r["served"]),
               "served_current_laws_with_misread": sum(1 for r in rows if r["misread"] and r["served"]
                                                       and r["currency"] == "current"),
               "laws_with_misread_by_lane": dict(by_lane),
               "laws_with_running_head_units": sum(1 for r in rows if r["running_head_units"]),
               "pages_with_misread": len({(u[1], u[5]) for u in units_out}),
               "top_20": [{k: r[k] for k in ("document_id", "title", "lane", "misread", "scored", "laws_citing",
                                             "judgment_refs", "served")} for r in rows[:20]]}
    (a.out / "garble-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "top_20"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
