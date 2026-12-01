"""hard_export.py OUT [--per-family N] : seeds and question briefs for the hard families (D-235; FINETUNE-PLAN §3.5c).

The template questions are one section at a time, so v1 holds 106 hard prompts of 2,540. Hardness comes from situations
that need a second provision, an exception, a missing fact, or a place. Each family picks its seeds from the database,
deterministically (md5 order), and the rewriting model on Kaggle (gen_smoke_kernel.py, as rewrite1) writes the question
from a family brief. hard_import.py then sends it through the real retrieve() and keeps it only if the packet holds
every unit in the seed's `need_units`. That check is what makes a question hard, not the brief's wording.

  H1 conflict   a unit that applies "notwithstanding" or "subject to" another, resolved (provision_reference);
                the situation is one both bear on. need: both units
  H2 exception  a section with a proviso (provision kind 'proviso'); the person's facts fall inside the proviso, so
                the main rule alone answers wrongly. need: the section
  H3 missing    a section of a family or personal law whose effect turns on a condition (age, religion, sex, marriage,
                a period); the question leaves the deciding fact OUT. need: the section
  H4 place      a provincial section whose heading another province's law shares; the person says where they are.
                need: the section (its own province's)
  H6 chain      a penalty section that refers to another section of its own law (the offence is there, the punishment
                here); the person asks what happens if they do the act. need: both units
  H7 partial    a section whose detail is "as may be prescribed"; the person asks for that detail (a fee, a form, a
                time). need: the section. A good answer gives the rule and says the detail is in rules not held.
H5 (an earlier date) needs the import to retrieve at a past `as_of`; it is built after these six.

Rules every family keeps: released, current, English Acts, Ordinances, Orders and constitutions; never a held-out law
(trim_examples.held_out); never a golden gold unit or one inside or around it (build_questions.near_gold); at most one
seed per law per family (two in ICT, AJK and GB, which have few laws). Only statute text leaves the laptop.
Writes OUT/prompts.json and OUT/config.json (a private Kaggle dataset) and OUT/seeds.jsonl (stays here).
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

from nizam.generation.prompt import clean, law_name  # noqa: E402
from tools.finetune.build_questions import KINDS, askable, gold_paths, near_gold  # noqa: E402
from tools.finetune.rewrite_export import PLACE, SCHEMA  # noqa: E402
from tools.finetune.trim_examples import held_out  # noqa: E402

PLACES = ("fed", "punjab", "sindh", "kp", "balochistan", "ict", "ajk", "gb")
SMALL = {"ict", "ajk", "gb"}
# seeds a law may give a family: family law has few laws and many sections that turn on a fact (H3); a province's
# citizen-facing laws are fewer than the federal statute book (H4)
PER_LAW = {"H3": 8, "H4": 2}
FAMILY_LAW = re.compile(r"muslim|family|dissolution|guardian|dowry|marriage|divorce|inheritance|succession|waqf|"
                        r"\bhindu|christian|sikh|parsi|child|minor|majority|maintenance|domestic violence", re.I)
# H3: the personal facts a family-law answer turns on. A section needs two DIFFERENT ones (read after the laws' names
# are removed: "the Christian Marriage Act" is not a fact about anyone), so registry and office sections drop out.
CONDITION = re.compile(r"\b(age of|years of age|minor|attained|female|woman|girl|boy|wife|husband|muslim|non-muslim|"
                       r"hindu|christian|sikh|parsi|married|unmarried|widow|divorced|father|mother|child(?:ren)?|"
                       r"guardian|pregnan\w*|iddat|talaq|khula)\b", re.I)
LAW_NAME = re.compile(r"\b(?:[A-Z][\w'()&,-]*\s+(?:(?:and|of|the|for|on|in|&)\s+)?){1,8}(?:Act|Ordinance|Order|Code|Rules)\b"
                      r"(?:,?\s*\d{4})?")
# H4: subjects the public asks about, by the law's title (an office's "Leave" heading is shared too, and nobody asks)
CITIZEN_TOPIC = re.compile(r"rent|tenan|land|revenue|pre-?emption|mutation|stamp|court fee|labou?r|wage|employ|shop|"
                           r"factor|police|consumer|school|education|domestic|child|marriage|family|food|motor|vehicle|"
                           r"municipal|local government|registration|limitation|evidence|criminal|civil procedure|"
                           r"price|hoarding|health|drug|water|electric|building|property|transfer", re.I)
# H7: a prescribed detail a person can ask for
PRESCRIBED_DETAIL = (r"(fee|form|application|period|time|amount|rate|charges?|deposit|security)[^.;]{0,80}"
                     r"as may be prescribed|as may be prescribed[^.;]{0,40}(fee|form|application)")


def conditions(text: str) -> set[str]:
    return {m.lower() for m in CONDITION.findall(LAW_NAME.sub(" ", text or ""))}
PENALTY = re.compile(r"penalt|punish|offence", re.I)

COMMON = """You write test questions for a Pakistani legal information service. A real person in Pakistan describes
their OWN situation in one to three plain sentences (first person: "I", "my brother", "our shop"), then asks what the
law says. Ordinary words, the way people talk, not the provision's words. Never name a section, article, clause or
number of the law, never write a law's year, never quote. You may name the law in ordinary words, or not at all. Ask
for information, not a strategy. Then write the SAME question in Urdu script (urdu) and in Roman Urdu as Pakistanis
type it on a phone (roman_urdu): same facts, natural, not word for word. Return only the JSON object.

What makes THIS question hard (follow it exactly):
"""
BRIEFS = {
    "H1": ("Provision A applies {how} provision B. Write a situation where BOTH provisions bear on the person's facts, so "
           "the answer depends on how the two fit together. Do not say which one wins and do not use the words "
           "'notwithstanding' or 'subject to'."),
    "H2": ("The provision has a main rule and a proviso or exception. Write a situation whose facts fall INSIDE the "
           "proviso or exception, so that the main rule alone would give the wrong answer. Do not mention that there is "
           "an exception."),
    "H3": ("The provision's effect depends on a condition (an age, religion, sex, marriage, a period of time, who did "
           "something). Write the situation WITHOUT stating the fact that decides it, so the honest answer must say "
           "'it depends on ...'. Give the other facts naturally."),
    "H4": ("Provinces have their own laws on this subject. The person lives in {place}: say so naturally (a city or the "
           "province). Write a situation the provision decides."),
    "H6": ("Provision A makes a person liable for doing what provision B forbids or requires. Write a situation where "
           "the person is about to do, or has done, what provision B is about, and asks what can happen to them."),
    "H7": ("The provision leaves a detail (a fee, a form, a time, an amount, a procedure) to rules 'as may be "
           "prescribed'. Write a situation where the person asks for exactly that detail."),
}


def serving_laws(cur) -> dict:
    """{instrument id: (title, place)} for the released, current, English laws people ask about"""
    out = {}
    for place in PLACES:
        cur.execute("""SELECT s.instrument_id::text, coalesce(i.short_title, i.display_title)
                         FROM mv_instrument_serving s JOIN instrument i ON i.id = s.instrument_id
                        WHERE s.jurisdiction = %s AND s.currency = 'current' AND i.kind = ANY(%s)
                          AND coalesce(s.text_language, 'en') = 'en' AND i.duplicate_of IS NULL""",
                    ("fed" if place == "ict" else place, list(KINDS)))
        for iid, t in cur.fetchall():
            if place in ("fed", "ict") and (place == "ict") != ("islamabad" in (t or "").lower()):
                continue
            if not held_out(iid):
                out[iid] = (t or "", place)
    return out


def unit_texts(cur, paths: list[str]) -> dict:
    """{unit path: its words with sub-sections and provisos, current versions, in order}"""
    if not paths:
        return {}
    cur.execute("""SELECT a.ancestor_path::text, string_agg(v.text_en, ' ' ORDER BY p.path)
                     FROM provision_ancestor a
                     JOIN provision p ON p.id = a.provision_id AND p.is_active
                     JOIN provision_version v ON v.provision_id = p.id AND upper_inf(v.validity)
                    WHERE a.ancestor_path = ANY(%s::ltree[]) GROUP BY 1""", (paths,))
    return dict(cur.fetchall())


def seeds_h1(cur, laws):
    cur.execute("""SELECT r.kind::text, su.id::text, su.path::text, su.label, su.heading, su.instrument_id::text,
                          du.id::text, du.path::text, du.label, du.heading, du.instrument_id::text
                     FROM provision_reference r
                     JOIN provision sp ON sp.id = r.src_provision_id AND sp.is_active
                     JOIN provision su ON su.instrument_id = sp.instrument_id AND su.is_active
                                      AND su.kind IN ('section', 'article') AND sp.path <@ su.path
                     JOIN provision du ON du.id = r.dst_unit_id AND du.is_active AND du.kind IN ('section', 'article')
                    WHERE r.kind IN ('subject_to', 'notwithstanding') AND r.src_instrument_id = ANY(%s::uuid[])
                      AND r.dst_instrument_id = ANY(%s::uuid[]) AND su.id <> du.id
                    ORDER BY md5(r.id::text)""", (list(laws), list(laws)))
    for kind, aid, apath, alab, ahead, alaw, bid, bpath, blab, bhead, blaw in cur.fetchall():
        yield dict(family="H1", law=alaw, need_units=[aid, bid], paths=[apath, bpath], laws=[alaw, blaw],
                   headings=[ahead, bhead], how="notwithstanding" if kind == "notwithstanding" else "subject to")


def _sections(cur, laws, where: str, params=()):
    cur.execute(f"""SELECT u.id::text, u.path::text, u.heading, u.instrument_id::text FROM provision u
                     WHERE u.instrument_id = ANY(%s::uuid[]) AND u.is_active AND u.kind IN ('section', 'article')
                       AND u.heading IS NOT NULL AND {where}
                     ORDER BY md5(u.id::text)""", (list(laws), *params))
    return cur.fetchall()


def seeds_h2(cur, laws):
    rows = _sections(cur, laws, """EXISTS (SELECT 1 FROM provision q WHERE q.instrument_id = u.instrument_id
                                     AND q.is_active AND q.kind = 'proviso' AND q.path <@ u.path)""")
    for uid, path, head, law in rows:
        yield dict(family="H2", law=law, need_units=[uid], paths=[path], laws=[law], headings=[head])


def seeds_h3(cur, laws):
    """family and personal laws first, then any section whose words carry a personal fact (child labour, juvenile
    justice, protection of women): the two-fact rule (conditions()) is applied after the words are read"""
    fam = [i for i, (t, _) in laws.items() if FAMILY_LAW.search(t)]
    for uid, path, head, law in _sections(cur, fam, "TRUE"):
        yield dict(family="H3", law=law, need_units=[uid], paths=[path], laws=[law], headings=[head])
    rest = [i for i in laws if i not in set(fam)]
    facts = r"(years of age|age of|\mminor\M|woman|female|wife|husband|widow|guardian|muslim|hindu|christian)"
    for uid, path, head, law in _sections(cur, rest, """EXISTS (SELECT 1 FROM provision q
                                     JOIN provision_version v ON v.provision_id = q.id AND upper_inf(v.validity)
                                     WHERE q.instrument_id = u.instrument_id AND q.is_active AND q.path <@ u.path
                                       AND v.text_en ~* %s)""", (facts,)):
        yield dict(family="H3", law=law, need_units=[uid], paths=[path], laws=[law], headings=[head])


def seeds_h4(cur, laws):
    prov = [i for i, (t, p) in laws.items() if p not in ("fed", "ict") and CITIZEN_TOPIC.search(t)]
    cur.execute("""SELECT lower(p.heading) FROM provision p JOIN mv_instrument_serving s ON s.instrument_id = p.instrument_id
                    WHERE p.instrument_id = ANY(%s::uuid[]) AND p.is_active AND p.kind = 'section'
                      AND p.heading IS NOT NULL
                    GROUP BY 1 HAVING count(DISTINCT s.jurisdiction) > 1""", (prov,))
    shared = [h for (h,) in cur.fetchall()]
    for uid, path, head, law in _sections(cur, prov, "lower(u.heading) = ANY(%s)", (shared,)):
        yield dict(family="H4", law=law, need_units=[uid], paths=[path], laws=[law], headings=[head])


def seeds_h6(cur, laws):
    cur.execute("""SELECT su.id::text, su.path::text, su.heading, du.id::text, du.path::text, du.heading,
                          su.instrument_id::text
                     FROM provision_reference r
                     JOIN provision sp ON sp.id = r.src_provision_id AND sp.is_active
                     JOIN provision su ON su.instrument_id = sp.instrument_id AND su.is_active AND su.kind = 'section'
                                      AND sp.path <@ su.path
                     JOIN provision du ON du.id = r.dst_unit_id AND du.is_active AND du.kind = 'section'
                    WHERE r.kind = 'refers_to' AND r.src_instrument_id = ANY(%s::uuid[])
                      AND r.dst_instrument_id = r.src_instrument_id AND su.id <> du.id
                      AND su.heading ~* '(penalt|punish)' AND du.heading IS NOT NULL
                      AND du.heading !~* '(penalt|punish|definition|short title)'
                    ORDER BY md5(r.id::text)""", (list(laws),))
    for aid, apath, ahead, bid, bpath, bhead, law in cur.fetchall():
        yield dict(family="H6", law=law, need_units=[aid, bid], paths=[apath, bpath], laws=[law, law],
                   headings=[ahead, bhead])


def seeds_h7(cur, laws):
    rows = _sections(cur, laws, """EXISTS (SELECT 1 FROM provision q JOIN provision_version v ON v.provision_id = q.id
                                       AND upper_inf(v.validity)
                                     WHERE q.instrument_id = u.instrument_id AND q.is_active AND q.path <@ u.path
                                       AND v.text_en ~* %s)
                                   AND u.heading !~* '(audit|accounts?|budget|fund|annual report)'""", (PRESCRIBED_DETAIL,))
    for uid, path, head, law in rows:
        yield dict(family="H7", law=law, need_units=[uid], paths=[path], laws=[law], headings=[head])


FAMILIES = {"H1": seeds_h1, "H2": seeds_h2, "H3": seeds_h3, "H4": seeds_h4, "H6": seeds_h6, "H7": seeds_h7}


def take(stream, laws: dict, gold: set, want: int) -> list[dict]:
    """the first `want` seeds in md5 order that pass the family-wide rules"""
    per_law, out = collections.Counter(), []
    for s in stream:
        if len(out) >= want:
            break
        if any(l not in laws for l in s["laws"]) or any(near_gold(p, gold) for p in s["paths"]):
            continue
        if not all(h and askable(h) for h in s["headings"]):        # every unit has a heading a person would ask about
            continue
        place = laws[s["law"]][1]
        if per_law[(s["family"], s["law"])] >= PER_LAW.get(s["family"], 2 if place in SMALL else 1):
            continue
        per_law[(s["family"], s["law"])] += 1
        s["place"] = place
        out.append(s)
    return out


def brief(s: dict, texts: dict, laws: dict) -> tuple[str, str]:
    """(system, user): the family's brief and the provisions' words"""
    how = BRIEFS[s["family"]].format(how=s.get("how", ""), place=PLACE.get(s["place"], s["place"]))
    parts = [f"Place: {PLACE.get(s['place'], s['place'])}"]
    names = "AB" if len(s["paths"]) > 1 else "A"
    for n, path, law, head in zip(names, s["paths"], s["laws"], s["headings"]):
        parts.append(f"Provision {n} ({law_name(laws[law][0]) or 'this law'}; heading: {clean(head or '')}):\n"
                     f"{clean(texts.get(path) or '')[:1600]}")
    return COMMON + how + "\n", "\n\n".join(parts)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--per-family", type=json.loads,
                    default={"H1": 400, "H2": 250, "H3": 300, "H4": 150, "H6": 200, "H7": 100})
    a = ap.parse_args()
    from nizam.storage.db import connect
    gold = gold_paths()
    picked = []
    with connect() as c, c.cursor() as cur:
        laws = serving_laws(cur)
        for fam, want in a.per_family.items():
            got = take(FAMILIES[fam](cur, laws), laws, gold, want * 8 if fam == "H3" else want)
            if fam == "H3":                   # a family-law section whose words carry a deciding condition
                texts = unit_texts(cur, [s["paths"][0] for s in got])
                got = [s for s in got if len(conditions(texts.get(s["paths"][0]))) >= 2][:want]
            picked += got
            print(f"{fam}: {len(got)} of {want}", file=sys.stderr)
        texts = unit_texts(cur, sorted({p for s in picked for p in s["paths"]}))
    rows = []
    for i, s in enumerate(picked):
        if not all(texts.get(p) for p in s["paths"]):
            continue
        system, user = brief(s, texts, laws)
        rid = f"hq-{s['family']}-{i:04d}"
        rows.append((dict(request_id=rid, messages=[{"role": "system", "content": system},
                                                    {"role": "user", "content": user}], json_schema=SCHEMA),
                     dict(request_id=rid, family=s["family"], place=s["place"], law=s["law"],
                          need_units=s["need_units"], laws=s["laws"])))
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "prompts.json").write_text(json.dumps([r for r, _ in rows], ensure_ascii=False), encoding="utf-8")
    (a.out / "config.json").write_text(json.dumps(dict(k=1, temperature=0.7, time_budget_s=39000)))
    with open(a.out / "seeds.jsonl", "w", encoding="utf-8") as f:
        for _, s in rows:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    print(json.dumps(dict(seeds=len(rows), by_family=collections.Counter(s["family"] for _, s in rows),
                          by_place=collections.Counter(s["place"] for _, s in rows))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
