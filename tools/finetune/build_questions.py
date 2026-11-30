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
                  r"(general )?power to (make|frame|amend|exempt|delegate|remove)|.*not to invalidate|"
                  r"rules|regulations|bye-?laws|commencement|amendment of |"
                  r"extent|application|act to override|ordinance to override|act to have overriding|overriding effect|"
                  r"indemnity|protection of action|removal of difficult|validation|transitory|"
                  # a heading that is a clause reads badly as a question ("... about if claim established ...")
                  r"if |where |when |whether |in case |notwithstanding |subject to |nothing in )")
# laws people ask about: Acts, Ordinances, Orders and constitutions; rules, regulations, notifications and SROs are
# mostly service and procedure schedules whose headings are posts and forms
KINDS = ("act", "ordinance", "order", "constitution")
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


# service-rule posts and office lists are headings nobody asks about ("driver (BPS-04)", "Section Officers in S&GAD")
POSTS = re.compile(r"\bBPS\b|BPS-|\bS&GAD\b|Section Officers?|Under Secretar|Assistant Director|Superintendent \(|"
                   r"\bpost of\b|\(\s*\d+\s*\)\s*$")


def tidy_title(title: str) -> str:
    """the law's title as a person writes it: no leading "The" (the template adds it), title case for an all-caps one"""
    t = " ".join(title.split())
    t = re.sub(r"^(the\s+)+", "", t, flags=re.I).rstrip(" .")
    letters = [c for c in t if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.8:
        # roman numerals ("Part II") and bracketed short forms ("(PEMRA)") stay capitals; the rest is title case
        t = " ".join(w.upper() if re.fullmatch(r"x{0,3}(ix|iv|v?i{0,3}),?|\([a-z]{2,6}\),?", w) and w.strip(",")
                     else "-".join(re.sub(r"[a-z]", lambda m: m.group().upper(), x, count=1) for x in w.split("-"))
                     for w in t.lower().split())
        t = re.sub(r"\b(Of|And|For|The|In|On|To|By)\b", lambda m: m.group(1).lower(), t)
    return re.sub(r"\bBaln\b\.?", "Balochistan", t)     # the Balochistan portal's short form, never how people write


def askable(heading: str) -> bool:
    h = heading.strip()
    letters = [c for c in h if c.isalpha()]
    mostly_caps = letters and sum(c.isupper() for c in letters) / len(letters) > 0.6 and len(letters) > 6
    marker = re.search(r"\d+\[|\[\.\.\.\]", h)       # an amendment marker left in the heading ("General 432[...] Audit")
    return not (SKIP.match(h) or POSTS.search(h) or mostly_caps or marker)


# the drafting patterns the policy teaches (FINETUNE-PLAN section 3.1; counts in the statute book, D-202)
PATTERNS = {
    "subject_to": r"\bsubject to\b", "prescribed": r"\bas may be prescribed\b", "means": r"\bmeans\b",
    "includes": r"\bincludes?\b", "deemed": r"\bshall be deemed\b", "notwithstanding": r"\bnotwithstanding\b",
    "within_period": r"\bwithin (\w+|\d+)( \(\d+\))? (days|months|years)\b", "not_less_than": r"\bnot (be )?less than\b",
    "may_extend_to": r"\bmay extend to\b", "proviso": r"\bprovided (further )?that\b",
}
PATTERN_QUOTA = 0.07     # of a place's questions, at least this share for each pattern before the plain fill
OPEN_SHARE = 0.10        # deliberately open questions: a heading several laws share, asked without a law


def patterns_in(text: str) -> set[str]:
    return {k for k, rx in PATTERNS.items() if re.search(rx, text, re.I)}


def pick(cands: list[dict], want: int) -> list[dict]:
    """candidates in their fixed order -> `want` of them: first until every drafting pattern has its quota, then the rest
    in order; about one in ten taken from shared headings is marked open (asked without its law)"""
    quota = max(1, round(want * PATTERN_QUOTA))
    have = {k: 0 for k in PATTERNS}
    taken, rest = [], []
    for x in cands:
        if len(taken) < want and any(have[k] < quota for k in x["patterns"]):
            taken.append(x)
            for k in x["patterns"]:
                have[k] += 1
        else:
            rest.append(x)
    taken += rest[:max(0, want - len(taken))]
    n_open, max_open = 0, round(want * OPEN_SHARE)
    for x in taken:
        x["open"] = bool(x.get("shared")) and n_open < max_open
        n_open += x["open"]
    return taken


def question(heading: str, label: str, title: str, pid: str, open_: bool = False) -> tuple[str, str]:
    h = " ".join(heading.strip().rstrip(".:").split())
    title = tidy_title(title)
    roll = int(hashlib.md5(pid.encode()).hexdigest(), 16)
    if open_:
        return f"What does the law say about {h[0].lower() + h[1:]}?", "open"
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
            # two cheap steps (the release view sorted over a whole place ran for over half an hour): the current,
            # served, English laws of the place from the serving snapshot, then their active sections
            # ICT has no statute book of its own here: its laws are federal laws for Islamabad, by title
            cur.execute("""SELECT s.instrument_id, coalesce(i.short_title, i.display_title)
                             FROM mv_instrument_serving s JOIN instrument i ON i.id = s.instrument_id
                            WHERE s.jurisdiction = %s AND s.currency = 'current' AND i.kind = ANY(%s)
                              AND coalesce(s.text_language, 'en') = 'en' AND i.duplicate_of IS NULL""",
                        ("fed" if place == "ict" else place, list(KINDS)))
            titles = {str(iid): t for iid, t in cur.fetchall()
                      if (place == "ict") == ("islamabad" in (t or "").lower())}
            if not titles:
                continue
            cur.execute("""
                SELECT p.id::text, p.path::text, p.label, p.heading, p.instrument_id::text
                  FROM provision p
                 WHERE p.instrument_id = ANY(%s::uuid[]) AND p.is_active AND p.kind = 'section'
                   AND p.heading IS NOT NULL AND length(p.heading) BETWEEN 6 AND 120
                 ORDER BY md5(p.id::text) LIMIT %s""", (list(titles), want * 6))
            cands = []
            for pid, path, label, heading, iid in cur.fetchall():
                if not titles.get(iid) or not askable(heading or ""):
                    continue
                if near_gold(path, gold):
                    excluded += 1
                    continue
                cands.append(dict(pid=pid, path=path, label=label, heading=heading, iid=iid))
            # the section's words with its sub-sections and provisos (current versions), for the drafting patterns
            cur.execute("""SELECT a.ancestor_path::text, string_agg(v.text_en, ' ')
                             FROM provision_ancestor a
                             JOIN provision p ON p.id = a.provision_id AND p.is_active
                             JOIN provision_version v ON v.provision_id = p.id AND upper_inf(v.validity)
                            WHERE a.ancestor_path = ANY(%s::ltree[]) GROUP BY 1""", ([x["path"] for x in cands],))
            words = dict(cur.fetchall())
            # a heading several laws of the place share: asked without a law, the question is open (section 3.1)
            cur.execute("""SELECT lower(p.heading) FROM provision p
                            WHERE p.instrument_id = ANY(%s::uuid[]) AND p.is_active AND p.kind = 'section'
                              AND p.heading IS NOT NULL
                            GROUP BY 1 HAVING count(DISTINCT p.instrument_id) > 1""", (list(titles),))
            shared = {h for (h,) in cur.fetchall()}
            for x in cands:
                x["patterns"] = patterns_in(words.get(x["path"]) or "")
                x["shared"] = (x["heading"] or "").lower() in shared
            for x in pick(cands, want):
                title = re.sub(r"\s*\([^)]*(repeal|under review|website|dated)[^)]*\)\s*", " ", titles[x["iid"]],
                               flags=re.I).strip()
                q, form = question(x["heading"], x["label"], title, x["pid"], open_=x["open"])
                rows.append(dict(qid=f"tq-{len(rows) + 1:05d}", question=q, jurisdiction=place, seed_provision=x["pid"],
                                 form=form, patterns=sorted(x["patterns"])))
    with open(a.out / "questions.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    forms, pats = {}, {}
    for r in rows:
        forms[r["form"]] = forms.get(r["form"], 0) + 1
        for k in r["patterns"]:
            pats[k] = pats.get(k, 0) + 1
    print(json.dumps(dict(questions=len(rows), excluded_near_gold=excluded, gold_paths=len(gold), forms=forms,
                          patterns=dict(sorted(pats.items())),
                          places={p: sum(r["jurisdiction"] == p for r in rows) for p in PER_PLACE})))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
