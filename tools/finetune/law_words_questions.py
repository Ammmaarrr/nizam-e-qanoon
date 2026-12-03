"""law_words_questions.py OUT [--definitions 400] [--conventions 400] : questions that teach the statute book's language
(D-235; FINETUNE-PLAN §3.5d), from the database, by template: no rewriting model, no Kaggle time for the questions.

The research behind it: continued training on raw domain text adds knowledge but hurts answering, while the same text
turned into reading tasks keeps it (Cheng et al., ICLR 2024, "Adapting LLMs via Reading Comprehension"); our corpus
(~70M tokens) is far below continued-pretraining scale anyway (SaulLM-7B used 30B). So the writer learns the law's
words as GROUNDED tasks in its own answer format, checked like every answer (grading.py: T0, T1, T4, conventions,
term retention).

  W1 definition   "What does "<term>" mean in the <law>?" from provision_definition (scoped definitions, one per law,
                  half of them "includes" definitions, which must never be called exhaustive)
  W2 convention   "What is the punishment for ..." / "What does the <law> say about ...", from sections whose words
                  carry a drafting convention the checks read: a ceiling ("may extend to"), a floor ("not less than"),
                  a fiction ("shall be deemed"), an Explanation. Balanced across the four.
  --more-means N --exclude DIR   (D-257) N further "means" definitions and nothing else: laws no question of DIR asks
                  about, terms DIR does not ask about first, no misread unit (docs/text-quality/garble-units.csv), no
                  amending law. The "includes" definitions are nearly used up (241 in all, 200 asked).
Questions go through build_prompts.py (the real retrieve(), as v1). Same rules as build_questions.py: released,
current, English laws; never a golden gold unit; never a held-out law. Writes OUT/questions.jsonl.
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

from nizam.generation.prompt import law_name  # noqa: E402
from tools.finetune.build_questions import askable, gold_paths, near_gold, tidy_title  # noqa: E402
from tools.finetune.hard_export import serving_laws  # noqa: E402
from tools.finetune.legal_terms import GENERIC  # noqa: E402

CONVENTIONS = {"ceiling": r"may extend to", "floor": r"not (be )?less than", "fiction": r"shall be deemed",
               "explanation": r"explanation\s*[.:\-–—]"}


def asked_name(title: str) -> str:
    """the law as a person names it: the portal's short forms written out ("Baln", "Edn")"""
    t = re.sub(r"\bEdn\b\.?", "Education", tidy_title(title or ""))
    return law_name(t) or "this law"


# an amending section or law is a list of edits to another law, and its heading carries that law's number
AMENDING = re.compile(r"(?i)amendment|\d")                       # a heading
AMENDING_LAW = re.compile(r"(?i)\(amendment\)|amendment act|amendment ordinance|\bfinance act\b")   # a law's title


def definition_questions(cur, laws: dict, gold: set, want: int) -> list[dict]:
    # a term at least two laws define: an OCR misspelling ("disirict") is defined once, by the law that misprints it
    cur.execute("""SELECT d.term, d.instrument_id::text, d.unit_id::text, u.path::text, v.text_en
                     FROM provision_definition d
                     JOIN (SELECT lower(term) AS k FROM provision_definition WHERE NOT empty
                            GROUP BY 1 HAVING count(DISTINCT instrument_id) >= 2) common ON common.k = lower(d.term)
                     JOIN provision u ON u.id = d.unit_id AND u.is_active
                     JOIN provision_version v ON v.id = d.version_id
                    WHERE d.instrument_id = ANY(%s::uuid[]) AND NOT d.empty AND cardinality(d.continuation) = 0
                      AND length(d.term) BETWEEN 4 AND 40
                    ORDER BY md5(d.id::text)""", (list(laws),))
    per_law, out, kinds, per_term = set(), [], collections.Counter(), collections.Counter()
    for term, law, unit, path, words in cur.fetchall():
        t = " ".join(term.split()).strip(" \"'“”‘’")
        if law in per_law or t.lower() in GENERIC or near_gold(path, gold) or not re.search(r"[a-z]", t) \
                or per_term[t.lower()] >= 3:                   # no one term teaches more than three
            continue
        kind = "includes" if re.search(r"\bincludes?\b", words or "", re.I) and not re.search(r"\bmeans\b", words or "",
                                                                                                re.I) else "means"
        if kinds[kind] >= want // 2:          # half "includes": the definition a writer most often misreads
            continue
        per_law.add(law)
        per_term[t.lower()] += 1
        kinds[kind] += 1
        name = asked_name(laws[law][0])
        out.append(dict(question=f"What does “{t}” mean in {name}?", jurisdiction=laws[law][1], seed_provision=unit,
                        form="definition", law=law, patterns=[kind]))
        if len(out) >= want:
            break
    return out


def more_means(cur, laws: dict, gold: set, want: int, prior: list[dict], misread: set) -> list[dict]:
    """`want` further "means" definitions under definition_questions' rules, from laws `prior` does not ask about; terms new
    to the set first, then terms asked fewer than three times in all"""
    used = {q["law"] for q in prior if q["form"] == "definition"}
    asked = collections.Counter(m.group(1).lower() for q in prior if (m := re.search("“(.+?)”", q["question"])))
    pool = [q for q in definition_questions(cur, {k: v for k, v in laws.items() if k not in used
                                                  and not AMENDING_LAW.search(v[0] or "")}, gold, 10 ** 6)
            if q["patterns"] == ["means"] and q["seed_provision"] not in misread]
    out, term = [], lambda q: re.search("“(.+?)”", q["question"]).group(1).lower()
    for fresh in (True, False):
        for q in pool:
            if len(out) >= want:
                return out
            t = term(q)
            if q not in out and (asked[t] == 0 if fresh else asked[t] < 3):
                asked[t] += 1
                out.append(q)
    return out


def convention_questions(cur, laws: dict, gold: set, want: int) -> list[dict]:
    out, per_law = [], set()
    for conv, rx in CONVENTIONS.items():
        cur.execute("""SELECT u.id::text, u.path::text, u.heading, u.instrument_id::text FROM provision u
                        WHERE u.instrument_id = ANY(%s::uuid[]) AND u.is_active AND u.kind = 'section'
                          AND u.heading IS NOT NULL
                          AND EXISTS (SELECT 1 FROM provision q JOIN provision_version v ON v.provision_id = q.id
                                        AND upper_inf(v.validity)
                                       WHERE q.instrument_id = u.instrument_id AND q.is_active AND q.path <@ u.path
                                         AND v.text_en ~* %s)
                        ORDER BY md5(u.id::text) LIMIT %s""", (list(laws), rx, want * 6))
        got = 0
        for uid, path, head, law in cur.fetchall():
            if got >= want // len(CONVENTIONS):
                break
            if (law, conv) in per_law or not askable(head) or near_gold(path, gold) or AMENDING.search(head) \
                    or AMENDING_LAW.search(laws[law][0]):
                continue
            per_law.add((law, conv))
            h = " ".join(head.strip().rstrip(".:").split())
            m = re.match(r"(?i)^(punishment|penalty)\s+for\s+(.+)$", h)
            name = asked_name(laws[law][0])
            q = (f"What is the {m.group(1).lower()} for {m.group(2)}?" if m
                 else f"What does {name} say about {h[0].lower() + h[1:]}?")
            out.append(dict(question=q, jurisdiction=laws[law][1], seed_provision=uid, form="convention", law=law,
                            patterns=[conv]))
            got += 1
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--definitions", type=int, default=400)
    ap.add_argument("--conventions", type=int, default=400)
    ap.add_argument("--more-means", type=int, default=0)
    ap.add_argument("--exclude", type=Path, help="with --more-means: the dir whose questions are already asked")
    a = ap.parse_args()
    if a.more_means and not a.exclude:
        ap.error("--more-means needs --exclude")
    from nizam.storage.db import connect
    gold = gold_paths()
    with connect() as c, c.cursor() as cur:
        laws = serving_laws(cur)
        first = 1
        if a.more_means:
            import csv
            prior = [json.loads(x) for x in open(a.exclude / "questions.jsonl", encoding="utf-8")]
            units = csv.DictReader(open(ROOT / "docs/text-quality/garble-units.csv", encoding="utf-8"))
            rows = more_means(cur, laws, gold, a.more_means, prior, {u["provision_id"] for u in units})
            first = 1 + max(int(q["qid"].split("-")[1]) for q in prior)        # qids go on from the earlier set's
        else:
            rows = definition_questions(cur, laws, gold, a.definitions) + convention_questions(cur, laws, gold,
                                                                                              a.conventions)
    a.out.mkdir(parents=True, exist_ok=True)
    with open(a.out / "questions.jsonl", "w", encoding="utf-8") as f:
        for i, r in enumerate(rows, first):
            f.write(json.dumps(dict(qid=f"lw-{i:05d}", **r), ensure_ascii=False) + "\n")
    print(json.dumps(dict(questions=len(rows), forms=collections.Counter(r["form"] for r in rows),
                          patterns=collections.Counter(p for r in rows for p in r["patterns"]),
                          places=collections.Counter(r["jurisdiction"] for r in rows))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
