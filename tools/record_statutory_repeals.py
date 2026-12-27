"""Record whole-enactment repeals that the corpus's own released Acts print (migration 0066).

Reads every released provision mentioning 'repealed' and keeps a clause only when ALL of these hold:

  * it names a whole enactment: '<Title> <Act|Ordinance|Regulation(s)|Rules|Order>, <year> [(number)] is/are/shall
    stand [hereby] repealed';
  * the repealing instrument is an ACT, or (D-352) an Ordinance the Constitution as held continues as permanent law:
    federal or provincial, promulgated in the Art. 270A window (5 July 1977 - 1985) or the Art. 270AA window (12 Oct
    1999 - 31 Dec 2003), and not itself recorded as lapsed (any other Ordinance's repeal can lapse with it: not
    settled here). A repealer later repealed itself still repealed: General Clauses Act, 1897, s. 6(a), a repeal
    does not "revive anything not in force or existing at the time at which the repeal takes effect";
  * no partial or qualifying words sit in the clause or just before it ('in its application to', 'so far as',
    'to the extent', 'except', 'save as', 'section/clause/rule/article/schedule N of');
  * title and year match EXACTLY ONE released canonical instrument of the SAME jurisdiction (titles folded for
    case, punctuation, footnote markers and the old spelling 'Sind'), and it is not the repealing instrument;
  * no released provision anywhere speaks of reviving that enactment (a revival makes the repeal's effect a legal
    question, so the clause is skipped).

Nothing is inferred beyond the clause: no repeal date (the repealing Act's commencement is not in the corpus), no
in-force claim for anything else. Dry run by default; --apply writes the rows not already standing.

    python tools/record_statutory_repeals.py            # report
    python tools/record_statutory_repeals.py --apply    # record
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

METHOD = "nizam.statutory_repeal_text/3"   # /2 D-352: an Ordinance continued by Art. 270A/270AA repeals too;
                                           # /3 D-422: titles after a lead-in, list items, 'stand repealed'
KIND = r"(?:Act|Ordinance|Regulations?|Rules|Order)"
# (D-422) a title may hold a bracketed part: 'Companies Profits (Workers Participation) Act, 1968', 'Charitable Funds
# (Regulation of Collections) Act, 1953'. The title pattern excluded every bracket, so no such title was ever read.
# A bracket holding only a label ('(1)', '(a)', '(iv)') is a sub-section or clause mark, and one holding a year a
# citation ('(Act No. V of 1910)'): neither is part of a title.
TITLE_BODY = r"(?:[^.;:()\n]|\((?!\s*(?:\d{1,3}|[ivxlc]{1,6}|[a-zA-Z]{1,2})\s*\))(?![^()\n]*\b(?:1[89]\d\d|20\d\d)\b)[^()\n]{1,80}\))"
REPEAL = re.compile(
    r"(?:^|[.;:]\s+|\(\d+\)\s*|\b(?:The|the)\s+)"
    r"(?P<title>(?:the\s+)?[A-Z]" + TITLE_BODY + r"{2,160}?\b" + KIND + r"),?\s*(?P<year>1[89]\d\d|20\d\d)"
    r"(?P<num>\s*\((?:[^()]|\([^()]*\))*\))?"
    r"(?P<qual>[^.;]{0,120}?)\s+(?:is|are|shall\s+stand|stands?)\s+(?:hereby\s+)?repealed", re.S)
# (D-352) 'as applicable to' / 'in relation to' between the title and the verb confine the repeal too: 'The Sind
# Courts Act, 1926, as applicable to Karachi and the Karachi Courts Order, 1956 are hereby repealed' (Civil Courts
# (Amendment) Ordinance, 1981, s.5) repeals the 1926 Act for Karachi only
QUALIFIER = re.compile(r"in\s+(?:its|their)\s+application|so\s+far\s+as|to\s+the\s+extent|insofar|in\s+so\s+far|"
                       r"as\s+applicable\s+to|as\s+applied\s+to|in\s+relation\s+to|"
                       r"except|save\s+as|section|clause|schedule|rule\s+\d|article", re.I)
AFTER_QUALIFIER = re.compile(r"in\s+(?:its|their)\s+application|so\s+far\s+as|to\s+the\s+extent|insofar|"
                             r"in\s+so\s+far|in\s+relation\s+to|as\s+applicable\s+to|except|save\s+as", re.I)
PART_BEFORE = re.compile(r"(section|clause|sub-section|rule|article|schedule)\s*[\dIVX()a-z]*\s*(of|in)\s*$", re.I)


MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december")
PRINTED_DATE = re.compile(r"\[\s*(\d{1,2})(?:st|nd|rd|th)?\s*(?:day of\s+)?(" + "|".join(MONTHS)
                          + r"),?\s*(\d{4})\s*\]", re.I)


def printed_commencement(head: str, comes_into_force_at_once: bool):
    """The repealing Act's commencement date, or None: exactly one bracketed date under its title (the first 3,000
    characters of its own text) AND a 'shall come into force at once' clause. Returns (date, basis)."""
    import datetime
    dates = {(int(d), m.lower(), int(y)) for d, m, y in PRINTED_DATE.findall((head or "")[:3000])}
    if len(dates) != 1 or not comes_into_force_at_once:
        return None, None
    d, m, y = dates.pop()
    try:
        on = datetime.date(y, MONTHS.index(m) + 1, d)
    except ValueError:
        return None, None
    return on, (f"the repealing Act prints '[{d} {m.title()}, {y}]' under its title and that it 'shall come into "
                "force at once'")


def norm(title: str | None) -> str:
    """A title folded for matching: case, punctuation, footnote markers, a leading 'the', 'Sind' -> 'Sindh',
    'AJ&K' -> 'Azad Jammu and Kashmir', '&' -> 'and' (AJK titles print both forms; 15 Nov 2026)."""
    t = re.sub(r"\d{1,2}\[", "", title or "").replace("’", "'").replace("‘", "'").lower()
    t = re.sub(r"\b\d{1,2}(?=[a-z])", "", t)
    t = re.sub(r"[\[\]]", "", t)
    t = re.sub(r"^the\s+", "", t.strip())
    t = re.sub(r"\bsind\b", "sindh", t)
    t = re.sub(r"\baj\s*&\s*k\b", "azad jammu and kashmir", t)
    t = t.replace("&", " and ")
    t = re.sub(r"[^a-z0-9]+", " ", t.replace("'", "")).strip()
    # (16 Nov 2026) one place under several names: the AJK Rent Restriction Act, 1986 s.26 repeals "the Azad Jammu
    # and Kashmir Rent Restriction Act, 1952", held as "The Azad Kashmir Rent Restriction Act, 1952" -- missed, and
    # then presumed in force. A repeal clause and a held title naming the same place differently now meet.
    t = re.sub(r"\b(?:azad\s+jammu\s+and\s+kashmir|azad\s+jammu\s+kashmir|azad\s+kashmir|a\s*j\s*k)\b", "ajk", t)
    t = re.sub(r"\b(?:north\s+west\s+frontier\s+province|n\s*w\s*f\s*p)\b", "khyber pakhtunkhwa", t)
    t = re.sub(r"\bbaluchistan\b", "balochistan", t)
    # (17 Nov 2026) the AJK Judicial Board Act, 1974 s.16 repeals sections of 'the Azad Jammu and Kashmir Court and
    # Laws Code, 1949', held as '... Courts And Laws Code 1949'
    t = re.sub(r"\bcourt and laws code\b", "courts and laws code", t)
    return t


# the law's own citation printed after its title in AJK short titles: '... Act, 1960 (Act No V of 1960)'
PRINTED_CITATION = re.compile(r"(?:\s*\(\s*(?:act|ordinance|ord|regulation|order|p\.\s*o|president'?s\s+order)\.?\s*"
                              r"(?:no\.?\s*)?[ivxlc0-9]+\s+of\s+\d{4}\s*\)\s*\.?)+\s*$", re.I)


# the official portal's repeal annotation carried in a catalogue title (16 Nov 2026): 'Boilers Act, 1923(Repeal by
# Ord. 52 of 2001, S, 610)', '(Repealed vide Act XVIII of 2020) THE AZAD JAMMU AND KASHMIR ...'. It is the portal's
# note, not part of the law's title, and it kept 40 such laws from ever matching the clause that repeals them.
PORTAL_REPEAL_NOTE = re.compile(r"[\(\[]\s*(?:rep\.|repeal(?:ed)?)\s*(?:by|vide|through)\b[^\)\]]*(?:[\)\]]|$)", re.I)


def title_key(short_title: str | None) -> str:
    """An instrument's stored title without its trailing printed citation and year (and without a portal repeal
    annotation or an unmatched closing bracket the catalogue left on it)."""
    t = PORTAL_REPEAL_NOTE.sub(" ", short_title or "")
    t = re.sub(r"\)+\s*$", "", t) if t.count(")") > t.count("(") else t
    t = PRINTED_CITATION.sub("", t.strip())
    return norm(re.sub(r",?\s*(1[89]\d\d|20\d\d)\s*\.?\s*$", "", t.strip()))


# (16 Nov 2026) a clause that repeals a LIST names the later enactments in the words between the first year and the
# verb: 'The Child Marriage Restraint Act, 1929 (XIX of 1929) and the Punjab Child Marriage Restraint Ordinance 2026
# (I of 2026) are hereby repealed'. Only the first title was matched; each listed one is now a clause of its own.
LISTED = re.compile(r"(?:^|,\s*and\b|,|;|\band\b)\s*(?:the\s+)?(?P<title>[A-Z](?:[^.;:()\n,]|\((?!\s*(?:\d{1,3}|[ivxlc]{1,6}|[a-zA-Z]{1,2})\s*\))(?![^()\n]*\b(?:1[89]\d\d|20\d\d)\b)[^()\n]{1,80}\)){2,160}?\b" + KIND +
                    r"),?\s*(?P<year>1[89]\d\d|20\d\d)(?P<num>\s*\((?:[^()]|\([^()]*\))*\))?")
LIST_REPEAL = re.compile(
    r"(?:^|[.;:]\s+|\(\d+\)\s*|\b(?:The|the)\s+)"
    r"(?P<title>(?:the\s+)?[A-Z]" + TITLE_BODY + r"{2,160}?\b" + KIND + r"),?\s*(?P<year>1[89]\d\d|20\d\d)"
    r"(?P<num>\s*\((?:[^()]|\([^()]*\))*\))?"
    r"(?P<list>(?:\s*(?:,\s*and\b|,|\band\b)\s*(?:the\s+)?[A-Z]" + TITLE_BODY + r"{2,160}?\b" + KIND + r",?\s*(?:1[89]\d\d|20\d\d)"
    r"(?:\s*\((?:[^()]|\([^()]*\))*\))?){1,8})"
    # (D-422) words between the list and its verb ('... and the Dourine Act, 1910 in their application to Punjab are
    # hereby repealed', Punjab Animal Health Act, 2019 s.31(1)) qualify every item: read, and passed on as `qual`
    r"(?P<lq>[^.;]{0,120}?)"
    r"\s+(?:are|shall\s+stand|stand)\s+(?:hereby\s+)?repealed", re.S)


def listed_repeals(text: str) -> list[dict]:
    """The second and later enactments of every list repeal in `text` (the first is repeal_clauses' match). A list
    is read only when it is nothing but titles with years and citations joined by commas and 'and', and the verb
    follows directly ('are hereby repealed'); anything else in it -- a qualifier, a section -- reads nothing."""
    found = []
    for m in LIST_REPEAL.finditer(text or ""):
        before = text[max(0, m.start() - 60):m.start()]
        after = re.split(r"(?<=[.;])\s", text[m.end():m.end() + 160], maxsplit=1)[0]
        lq = m.group("lq") or ""
        part = bool(PART_BEFORE.search(before) or QUALIFIER_PART.search(m.group("list")))
        # (D-422) a qualifier opening the sentence binds every item: 'So far as the religious endowments included in
        # this Act are concerned the Religious Endowment Act, 1863, and the Charitable and Religious Trust Act, 1920,
        # are hereby repealed' (KP Sikh Religious Endowment Act, 1944 s.52)
        lead = m.group("title")[:max(0, m.group("title").rfind(" the ") + 1)] if " the " in m.group("title") else ""
        qualified = bool(part or AFTER_QUALIFIER.search(after) or QUALIFIER.search(m.group("list"))
                         or QUALIFIER.search(lq) or AFTER_QUALIFIER.search(lead) or AFTER_QUALIFIER.search(before))
        # (D-422) the first enactment too: _single_clauses misses it when the rest of the list outruns its 120
        # characters ('(1) The Dourine Act, 1910 (Act No. V of 1910), and the Glanders and Farcy Act, 1899 (Act No.
        # XIII of 1899), in its application to ... are hereby repealed'); repeal_clauses keeps one of the two
        first = {"title": m.group("title").strip(), "year": int(m.group("year")), "num": m.group("num") or ""}
        for item in [first] + [{"title": i.group("title").strip(), "year": int(i.group("year")),
                                "num": i.group("num") or ""} for i in LISTED.finditer(m.group("list"))]:
            found.append({**item, "clause": " ".join(m.group(0).split()), "qualified": qualified, "listed": True,
                          "qual": lq, "after": after, "part": part, "lead": f"{before} {lead}".strip()})
    return found


def repeal_clauses(text: str) -> list[dict]:
    """Every whole-enactment repeal clause in `text`, with `qualified` True when partial or qualifying words apply;
    a list repeal contributes one clause per enactment it names (listed_repeals)."""
    single = _single_clauses(text)
    seen = {(norm(c["title"]), c["year"]) for c in single}
    return single + [c for c in listed_repeals(text) if (norm(c["title"]), c["year"]) not in seen]


def _single_clauses(text: str) -> list[dict]:
    found = []
    for m in REPEAL.finditer(text or ""):
        before = text[max(0, m.start() - 60):m.start()]
        # (16 Nov 2026) the named thing is not the whole enactment when:
        #  * it is something OF the Act: '... under section 28 (1) (g) of the University of Karachi Act, 1972 are
        #    hereby repealed' (2458; the segmenter split the sentence at '(g)', so the clause text starts 'of the');
        #  * the title runs on past its year into another enactment's: 'The Bombay District Police Act, 1890 (Repeal)
        #    Ordinance, 1955, is hereby repealed' repeals the 1955 Ordinance (5241), not the 1890 Act.
        num = (m.group("num") or "").strip()
        # a bracket after the year that is not a citation ('(Repeal)', '(Amendment)') means the title runs on; a list
        # ('The X Act, 1929 (XIX of 1929) and the Y Ordinance 2026 ... are hereby repealed') is a whole repeal of each
        # ('(Ordinance No. VIII)' is a citation without its year: a numeral is enough)
        runs_on = bool(num and not re.search(r"\d|\b[IVXLC]+\b", num))
        of_it = bool(re.search(r"\bof\s*$", before + m.group(0)[:m.start("title") - m.start()], re.I)
                     or re.match(r"\s*of\b", text or "", re.I) and m.start() < 8)
        if runs_on or of_it:
            found.append({"title": m.group("title").strip(), "year": int(m.group("year")),
                          "clause": " ".join(m.group(0).split()), "qualified": True, "part": True,
                          "num": m.group("num") or ""})
            continue
        # the qualifier may also FOLLOW the verb: '... is hereby repealed in its application to the Islamabad
        # Capital Territory' / '... repealed so far as it relates to ...' (up to the end of the sentence)
        after = re.split(r"(?<=[.;])\s", text[m.end():m.end() + 160], maxsplit=1)[0]
        # (D-422) a part named further back: 'Clause (5) of section 2 and sections 43, 44, ... 53, and 54 of the
        # Patents and Designs Act, 1911, (II of 1911) are hereby repealed' (Registered Designs Ordinance, 2000 s.36)
        # was recorded as a repeal of the whole Act: PART_BEFORE reads only the last words before the title
        part = bool(PART_BEFORE.search(before) or LEAD_PART.search(text[max(0, m.start() - 200):m.start()]))
        # (D-422) the verb's subject is not the title when the words between them name another thing: 'On commencement
        # of the Khyber Pakhtunkhwa Finance Act, 2024, all notifications with regard to the rates of royalties ...
        # shall stand repealed' (KP Mines and Minerals Act, 2017 s.66), or a schedule's row reads '... Act, 1975 (XXX
        # of 1975) 28 To stand repealed' (Punjab Water Act, 2019: section 28 only)
        qual_text = re.sub(r"hereinafter\b[^,]*", " ", m.group("qual") or "", flags=re.I)
        # what a whole repeal adds is not a narrowing: '... Act, 1974 (Act No. XIX of 1974) and the rules made there
        # under is hereby repealed' (Balochistan Wildlife (Protection) Act, 2014 s.96(1)); '... together with the Act
        # amending it and the rules made thereunder, is hereby repealed' (AJK Government Act, 1968 s.25(1))
        qual_text = re.sub(r"(?:and|together\s+with)\s+(?:the\s+|all\s+)?(?:acts?\s+amending\s+it|rules|"
                           r"regulations|orders|notifications|bye-?laws)(?:\s+(?:made|framed|issued)\s+there\s*-?\s*"
                           r"under)?", " ", qual_text, flags=re.I)
        if re.search(r"\b(?:all|any|every|such|notifications?|orders?|rules|regulations)\b", qual_text, re.I) \
                or re.search(r"\bto\s*$", qual_text, re.I):
            part = True
        found.append({"title": m.group("title").strip(), "year": int(m.group("year")),
                      "clause": " ".join(m.group(0).split()),
                      "qualified": bool(QUALIFIER.search(m.group("qual") or "") or part
                                        or AFTER_QUALIFIER.search(after)),
                      "qual": m.group("qual") or "", "after": after,
                      "part": part, "num": m.group("num") or ""})
    return found


# (D-422, 27 Dec 2026) a clause opening with words before its title: 'Subject as hereafter provided in this section the
# Pakistan General Sales Tax Act, 1948, is repealed' (Sales Tax Act, 1951 s.40(1)); 'On the coming into force of this
# Act, the Coal Mines Labour Welfare Fund Act, 1947 ... shall stand repealed' (Excise Duty on Minerals (Labour Welfare)
# Act, 1967 s.12(1)); 'The provisions of the Child Marriage Restraint Act, 1929, relating to the Province of Sindh are
# hereby repealed' (Sindh Child Marriages Restraint Act, 2013 s.13(1)). REPEAL starts the title at the sentence, so the
# title read was the whole lead-in and matched no law: 205 laws stayed served though a released law repeals them. The
# title is now also read from after each 'the' inside it, and the words dropped decide what the clause repeals:
#  * a part word joined to the title ('section 9 of the', 'clause (g) of the', 'Schedule to the') -- a part, never the
#    whole enactment;
#  * a qualifier ('except', 'save as', 'so far as', 'to the extent', 'only') -- not a whole repeal;
#  * 'provisions of the' -- the whole enactment only where a territorial qualifier confines it (the territorial
#    recorder); a whole repeal reads it as qualified;
#  * another year -- another enactment's words (a list or a run-on): not read here;
#  * anything else ('On the coming into force of this Act,', 'Subject as hereafter provided in this section') -- the
#    clause's own lead-in, which repeals the whole.
QUALIFIER_PART = re.compile(r"\b(?:sections?|sub-?sections?|clauses?|rules?\s*\d|articles?|schedules?|parts?|"
                            r"chapters?|paragraphs?|items?|entry|entries|proviso)\b", re.I)
# a part word that the lead-in ends on, joined to the title by 'of', 'to' or 'in' ('section 9 of the', 'the Schedule
# to the', 'Part II of the', 'Clause (5) of section 2 and sections 43, 44, ... and 54 of the' (Registered Designs
# Ordinance, 2000)); 'provided in this section the ...' names this law's own section, not the title's
LEAD_PART = re.compile(r"\b(?:sections?|sub-?sections?|clauses?|rules?|articles?|schedules?|parts?|chapters?|"
                       r"paragraphs?|items?|entry|entries|provisos?)\b[^;.]{0,160}?\b(?:of|to|in)\s*$", re.I)
PROVISIONS_OF = re.compile(r"\bprovisions?\s+of\s*$", re.I)
LEAD_YEAR = re.compile(r"\b(?:1[89]\d\d|20\d\d)\b")


def title_readings(title: str) -> list[tuple[str, str]]:
    """(title, how) readings of a clause's title: the title as read, then the words after each inner 'the', each with
    how the dropped lead-in reads: 'as read', 'lead-in', 'provisions of', 'part' or 'another enactment'."""
    out = [(title, "as read")]
    for m in re.finditer(r"\b[Tt]he\s+(?=[A-Z])", title):
        if m.start() == 0:
            continue
        lead, rest = title[:m.start()], title[m.end():]
        if LEAD_YEAR.search(lead):
            how = "another enactment"
        elif LEAD_PART.search(lead):
            how = "part"
        elif PROVISIONS_OF.search(lead):
            how = "provisions of"
        elif AFTER_QUALIFIER.search(lead) or re.search(r"\bonly\b", lead, re.I):
            how = "qualified lead-in"
        else:
            how = "lead-in"
        out.append((rest, how))
    return out


# (D-422, 27 Dec 2026) a repeal whose enactments are its child clauses: 'The following enactments are hereby repealed:--'
# then '(a) the Vaccination Act, 1880 (XIII of 1880);' (West Pakistan Vaccination Ordinance, 1958 s.16), '(a) the
# Co-operative Societies Act, 1912 3; and' (Co-operative Societies Act, 1925 s.72(1), a footnote marker after the
# year). The recorders read only provisions whose own text says 'repealed', so no item was ever read. An item is read
# when it is nothing but one enactment's title, year, citation and a joining word; anything more in it ('as
# applicable to the district of Karachi', 'sections 3 to 5 of') is that item's qualifier, read as any clause's is.
LIST_HEAD = re.compile(r"following\s+(?:enactments?|laws|acts|ordinances|regulations|rules|orders|instruments)"
                       r"(?P<hq>[^.:]{0,100}?)\s+(?:are|is|shall\s+stand|stand|shall\s+be|be)\s+(?:hereby\s+)?"
                       r"repealed\b", re.I)
LIST_ITEM = re.compile(
    r"^\s*(?:\(?(?:\d{1,3}|[ivxlc]{1,6}|[a-z]{1,2})[).]\s*)?(?:the\s+)?"
    r"(?P<title>[A-Z]" + TITLE_BODY + r"{2,160}?\b" + KIND + r"),?\s*(?P<year>1[89]\d\d|20\d\d)(?:\s*\d{1,2}(?!\d))?"
    r"(?P<num>\s*\((?:[^()]|\([^()]*\))*\))?(?P<rest>.*)$", re.S)
LIST_ITEM_END = re.compile(r"^\s*[;,.:]?\s*(?:and|or)?\s*[;,.]?\s*$", re.I)


def list_item_clauses(head: str, item: str) -> list[dict]:
    """The one enactment a repeal list's child clause names, as a clause, or []. head: the parent provision's text,
    which must say 'the following enactments ... are hereby repealed'."""
    h = LIST_HEAD.search(head or "")
    m = LIST_ITEM.match(" ".join((item or "").split()))
    if not h or not m:
        return []
    rest, hq = m.group("rest"), h.group("hq") or ""
    clean = bool(LIST_ITEM_END.match(rest))
    part = bool(PART_BEFORE.search(m.group("title")) or LEAD_PART.search(m.group("title")))
    return [{"title": m.group("title").strip(), "year": int(m.group("year")),
             "clause": " ".join(f"{' '.join(head.split())[:300]} {' '.join(item.split())}".split()),
             "qualified": part or not clean or bool(QUALIFIER.search(hq)), "listed": True, "child_item": True,
             "qual": (hq + " " + ("" if clean else rest)).strip(), "after": "", "part": part,
             "num": m.group("num") or ""}]


def clauses_of(prov: tuple) -> list[dict]:
    """The repeal clauses of one provision row: (iid, path, block, text) reads the text; (iid, path, block, text,
    head) is a child item of a repeal list whose parent says `head`."""
    if len(prov) > 4 and prov[4] is not None:
        return list_item_clauses(prov[4], prov[3])
    return repeal_clauses(prov[3])


LIST_CHILDREN_SQL = """
WITH head AS (
  SELECT p.instrument_id, p.path, v.text_en
    FROM v_release_instrument r JOIN provision p ON p.instrument_id = r.id AND p.is_active
    JOIN provision_version v ON v.provision_id = p.id AND upper_inf(v.validity)
   WHERE v.text_en ~* 'following\\s+(enactments?|laws|acts|ordinances|regulations|rules|orders|instruments)'
     AND v.text_en ~* 'repealed')
SELECT h.instrument_id::text, subpath(c.path, 3)::text, c.first_block, cv.text_en, h.text_en
  FROM head h
  JOIN provision c ON c.instrument_id = h.instrument_id AND c.is_active AND c.path <@ h.path
                  AND nlevel(c.path) = nlevel(h.path) + 1 AND nlevel(c.path) > 3
  JOIN provision_version cv ON cv.provision_id = c.id AND upper_inf(cv.validity)
 WHERE c.first_block IS NOT NULL"""


# (D-422, 27 Dec 2026) a repeal not yet in effect. Two forms:
#  * the repealer's own commencement is an OPEN question in the decision log: the Punjab Labour Code, 2026 comes into
#    force on a notified date (s.1(3)); the Punjab Gazette of 11 June 2026 still makes rules under an Act its s.435
#    repeals, and the notification has not been found (D-104, open). Its 26 repeals wait for it. Only a named open
#    question stops a repealer: most laws here commence by notification and carry no recorded date (Income Tax
#    Ordinance, 2001; Trade Marks Ordinance, 2001), and the owner presumption (D-039) holds them in force;
#  * the clause defers the repeal: 'the following laws shall stand repealed on such date the Federal Government may by
#    notification in the official Gazette appoint' (National Agri-trade and Food Safety Authority Act, 2026 s.34(1)).
DEFERRED = re.compile(r"on\s+such\s+(?:date|day)|by\s+notification|as\s+(?:the\s+)?(?:\w+\s+){0,3}may\s+appoint|"
                      r"from\s+(?:a|the)\s+date\s+to\s+be\s+notified", re.I)
# title keys (title_key) of repealers whose commencement is an open question, with the log entry holding it
COMMENCEMENT_OPEN = {"punjab labour code": "D-104"}
# (D-422) provisions that print a repeal but are not the repealer's own enactment, by (title key, relative path or
# None for every path): the Estacode reprints the service laws, their repeal clauses with them; the Emigration Act,
# 1976 document holds the Drugs Act, 1976 at its "s.45" (a document defect: the Drugs Act's own text records it); the
# Contempt of Court Act, 2012's declaration that the 1976 Act and the 2003 and 2004 Ordinances 'stand repealed' is
# left for a verified reading of the Act's standing (open item in D-422), never taken from the clause alone.
NOT_THE_REPEALER = {("estacode edition", None): "a compilation reprinting other laws",
                    ("emigration act", "s_45"): "another law's text inside this document (Drugs Act, 1976 s.45)",
                    ("emigration act", "s_45.ss_1"): "another law's text inside this document (Drugs Act, 1976 s.45)",
                    ("contempt of court act", None): "its standing is to be verified (D-422 open item)"}


def not_the_repealer(title: str, rel_path: str) -> str | None:
    """why a provision of the law titled `title` at `rel_path` is not read as a repeal by that law, or None"""
    key = title_key(title)
    year = re.search(r"(1[89]\d\d|20\d\d)", title or "")
    for (k, path), why in NOT_THE_REPEALER.items():
        if key.startswith(k) and (path is None or path == rel_path) and \
                (k != "contempt of court act" or (year and year.group(1) == "2012")) and \
                (k != "emigration act" or (year and year.group(1) == "1976")):
            return why
    return None
NOTIFIED_COMMENCEMENT_SQL = r"""
SELECT i.id::text, i.short_title
  FROM v_release_instrument r JOIN instrument i ON i.id = r.id
 WHERE i.commenced_on IS NULL"""


def commencement_open(rows) -> frozenset:
    """the ids among (id, short title) rows whose commencement is an open question (COMMENCEMENT_OPEN)"""
    return frozenset(iid for iid, title in rows if title_key(title) in COMMENCEMENT_OPEN)


def deferred(c: dict) -> bool:
    """True when the clause itself puts its repeal off to a date still to be notified"""
    return bool(DEFERRED.search(" ".join((c.get("clause", ""), c.get("qual", ""), c.get("after", "")))))


# D-352, 13 Dec 2026: the Income Tax Ordinance, 2001, s. 238 -- "The Income Tax Ordinance, 1979 ... shall stand
# repealed" -- was skipped because its repealer is an Ordinance, and the 1979 Ordinance was served as current law.
# The Constitution as held continues the Ordinances of two windows as permanent law: Art. 270A(3) ("in force
# immediately before" 1985 "shall continue in force until altered, repealed or amended by competent authority") and
# Art. 270AA(2) (laws "made between the twelfth day of October, one thousand nine hundred and ninety-nine and the
# thirty-first day of December, two thousand and three ... and still in force shall, continue to be in force until
# altered, repealed or amended"). Such an Ordinance's repeal clause stands as an Act's does. The windows are
# record_status.protected_reason's (the lapse test's), so the two tools cannot disagree about which Ordinance is
# permanent law. AJK and GB are outside Pakistan's Constitution and stay Act-only.
CONTINUED_WINDOWS = {"ordinance_continued_by_art270A_1977_1985", "ordinance_continued_by_art270AA_1999_2003"}
CONSTITUTION_PLACES = {"fed", "punjab", "sindh", "kp", "balochistan"}


def continued_ordinance(jur: str, year: int | None, enacted: str | None, status: str | None) -> str | None:
    """The Article continuing this Ordinance as permanent law ('ordinance_continued_by_art270A_1977_1985' or
    '..._art270AA_1999_2003'), or None. None also for an Ordinance recorded as lapsed. One later repealed itself
    still counts: its own repeal does not revive what it repealed (General Clauses Act, 1897, s. 6(a))."""
    if jur not in CONSTITUTION_PLACES or year is None or status == "lapsed":
        return None
    try:                                         # lazy: record_status imports this module
        from record_status import protected_reason
    except ImportError:
        from tools.record_status import protected_reason
    import datetime
    reason = protected_reason(year, datetime.date.fromisoformat(enacted) if enacted else None)
    return reason if reason in CONTINUED_WINDOWS else None


def resolve_hits(hits: list[str], clause_title: str, meta: dict, twins: frozenset) -> list[str]:
    """The instruments a clause repeals, from its title-and-year hits (16 Nov 2026):
      * one hit: it;
      * several hits that are all one law -- every pair a standing consolidated twin (0075), the as-made Gazette
        text and its consolidated text -- each of them: a repeal is a fact about the law, and A14 requires each
        text's 'repealed' to rest on its own row;
      * otherwise exactly one hit of the kind the clause names ('... Act, 1977' against an Act and a text whose kind
        was mis-inferred as a regulation from 'and Regulation of Cooperative Banking Act');
      * otherwise none (ambiguous)."""
    if len(hits) <= 1:
        return hits
    if all(frozenset((a, b)) in twins for i, a in enumerate(hits) for b in hits[i + 1:]):
        return list(hits)
    word = (clause_title.split() or [""])[-1].lower()
    kind = {"regulations": "regulation", "rules": "rules"}.get(word, word)
    same_kind = [h for h in hits if meta[h][1] == kind]
    return same_kind if len(same_kind) == 1 else []


def fold_plural(key: str) -> str:
    """a normalised title with each word's plural 's' folded ('maternity benefits ordinance' -> 'maternity benefit
    ordinance'). Used only when the exact title finds nothing, and only to a single law (D-103, 20 Nov 2026: the KP
    and Balochistan Maternity Benefits Acts repeal 'the West Pakistan Maternity Benefits Ordinance, 1958', held as
    '... Benefit Ordinance, 1958', which stayed served where it was repealed)."""
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in key.split())


# D-352, 13 Dec 2026: a clause and a held title that spell one law differently. Read from the 529 clauses that matched
# no held law: the catalogue's own misspellings ('COSTAL DEVELOPMENT AUTHORITY ORDINANCE, 1994', 'BADIN DEVELOPENT
# ...', 'GRANT OF PROPRIETORY RIGHTS'), 'Agriculture' for 'Agricultural' ('THE [KHYBER PAKHTUNKHWA] LAND TAX AND
# AGRICULTURE INCOME TAX ORDINANCE', repealed by the KP Agricultural Income Tax Act and served as current), words run
# together or split ('WILD LIFE', 'DADA BHOY', 'BREAST-FEEDING'), a dropped 'and' ('Karachi Water Sewerage Board
# Act'), OCR ('lncome'). Used only when the exact title and the plural fold find nothing, and only to a law of the
# same place, year and kind as the clause names, alone at that similarity.
NEAR_RATIO = 0.95
_NEAR_STOP = re.compile(r"\b(?:the|and|of|for|in|on)\b")
_PLACE_LEAD = {"sindh": "sindh", "punjab": "punjab", "kp": "khyber pakhtunkhwa", "balochistan": "balochistan",
               "ajk": "ajk", "gb": "gilgit baltistan", "fed": "pakistan"}


def near_key(key: str, jur: str = "") -> str:
    """a normed title with its small words, spaces and its own place's name in front taken out: the form two
    spellings of one title share ('sind wild life protection ordinance' and 'sindh wildlife protection ordinance')"""
    lead = _PLACE_LEAD.get(jur)
    if lead and key.startswith(lead + " "):
        key = key[len(lead) + 1:]
    return re.sub(r"\s+", "", _NEAR_STOP.sub(" ", key))


def near_hits(printed_key: str, jur: str, year: int, candidates: list[tuple[str, str, str]]) -> list[str]:
    """the one held law (id) whose title is the printed one spelt differently, or []. candidates: (title key, kind,
    id) of every held law of that place and year. The printed kind word must be the law's kind; the similarity of the
    near keys at least NEAR_RATIO; and only one law may reach the best similarity."""
    import difflib
    word = (printed_key.split() or [""])[-1]
    kind = {"regulations": "regulation", "rules": "rules"}.get(word, word)
    mine = near_key(printed_key, jur)
    scored: dict[str, float] = {}
    for key, k, iid in candidates:
        if k != kind or (key.split() or [""])[-1] != word:
            continue
        r = difflib.SequenceMatcher(None, mine, near_key(key, jur)).ratio()
        if r >= NEAR_RATIO:
            scored[iid] = max(r, scored.get(iid, 0.0))
    if not scored:
        return []
    best = max(scored.values())
    top = [i for i, r in scored.items() if r == best]
    return top


def lookup(c: dict, jur: str, iid: str, by_key: dict, by_fold: dict, by_place_year: dict,
           stats: collections.Counter) -> tuple[list[str], str, str]:
    """(hits, how, title) for a clause in place `jur`: its title as read (exact, plural-folded, spelt differently), then (D-422)
    the same for each reading after a lead-in (title_readings), the first that finds a law."""
    for title, how in title_readings(c["title"]):
        hits = by_key.get((jur, norm(title), c["year"]), [])
        if not hits:
            hits = by_fold.get((jur, fold_plural(norm(title)), c["year"]), [])
            if hits:
                stats["matched but for a plural"] += 1
        if not hits:
            hits = near_hits(norm(title), jur, c["year"],
                             [x for x in by_place_year.get((jur, c["year"]), []) if x[2] != iid])
            if hits:
                stats["matched as the same title spelt differently"] += 1
        if hits:
            return hits, how, title
    return [], "as read", c["title"]


def plan(instruments: list[tuple], provisions: list[tuple], revival_texts: list[str],
         twins: frozenset = frozenset(), continued: dict | None = None,
         uncommenced: frozenset = frozenset()) -> tuple[list[dict], dict]:
    """Decide the rows. instruments: (id, jurisdiction, kind, title, year, observation, ordinal[, display title]);
    provisions: (instrument id, relative path, first block, text); twins: frozenset of {instrument id, instrument id}
    pairs that are standing consolidated twins; continued: Ordinance id -> the Article continuing it as permanent law
    (continued_ordinance), whose repeal clauses stand as an Act's (D-352)."""
    continued = continued or {}
    by_key: dict = collections.defaultdict(list)
    by_fold: dict = collections.defaultdict(list)
    by_place_year: dict = collections.defaultdict(list)
    meta = {}
    for iid, jur, kind, title, year, obs, ordinal, *display in instruments:
        # the stored short title and (16 Nov 2026) the display title verified in the law's own print: either may be
        # the form a repealing clause names; one instrument is counted once however many of its titles match
        for t in {title_key(title), *(title_key(d) for d in display if d)}:
            if t and iid not in by_key[(jur, t, year)]:
                by_key[(jur, t, year)].append(iid)
            if t and iid not in by_fold[(jur, fold_plural(t), year)]:
                by_fold[(jur, fold_plural(t), year)].append(iid)
            if t:
                by_place_year[(jur, year)].append((t, kind, iid))
        meta[iid] = (jur, kind, title, obs, ordinal)
    revived = " ".join(norm(t) for t in revival_texts)
    stats: collections.Counter = collections.Counter()
    rows, seen = [], set()
    try:                                         # lazy: that module imports this one; run as a script or as tools.*
        from record_territorial_repeals import PROVINCES, clause_territory
    except ImportError:
        from tools.record_territorial_repeals import PROVINCES, clause_territory
    for prov in provisions:
        iid, rel_path, block = prov[0], prov[1], prov[2]
        jur, kind, _title, obs, ordinal = meta[iid]
        for c in clauses_of(prov):
            stats["clauses"] += 1
            own_copy = False
            if c["qualified"] and jur in PROVINCES and "qual" in c and not c["part"]:
                # (D-103) 'The West Pakistan Maternity Benefits Ordinance, 1958 ... is hereby repealed in its
                # application to the Balochistan Province' (Balochistan Maternity Benefits Act, 2022): a qualifier
                # that only names the repealer's own province repeals the whole of that province's own copy
                # (targets are looked up in the repealer's own jurisdiction, so this is that province's copy)
                terr, why = clause_territory(c["qual"], c["after"], jur)
                own_copy = terr == jur and why == "the clause confines the repeal to the repealer's territory"
                if own_copy:
                    stats["qualifier names only the repealer's own province"] += 1
            if c["qualified"] and not own_copy:
                stats["skipped: partial or qualified"] += 1; continue
            if kind != "act" and iid not in continued:
                stats["skipped: repealing instrument is not an Act"] += 1; continue
            if iid in uncommenced:
                stats["skipped: the repealer's commencement is an open question"] += 1; continue
            if not_the_repealer(meta[iid][2], rel_path):
                stats["skipped: not the repealer's own enactment"] += 1; continue
            if deferred(c):
                stats["skipped: the clause puts the repeal off to a notified date"] += 1; continue
            if kind != "act":
                stats["repealer: an Ordinance continued by " + continued[iid].split("_by_")[1]] += 1
            hits, how, read_title = lookup(c, jur, iid, by_key, by_fold, by_place_year, stats)
            if hits and how in ("part", "qualified lead-in", "provisions of") and not own_copy:
                stats["skipped: partial or qualified (lead-in)"] += 1; continue
            if hits and how == "another enactment":
                stats["skipped: the lead-in names another enactment"] += 1; continue
            if how == "lead-in":
                stats["title read after its lead-in"] += 1
            targets = resolve_hits(hits, c["title"], meta, twins)
            if not targets:
                stats["skipped: not held" if not hits else "skipped: ambiguous"] += 1; continue
            if len(targets) > 1:
                stats["twin texts of one law"] += 1
            elif len(hits) > 1:
                stats["resolved by the clause's kind word"] += 1
            if iid in targets:
                stats["skipped: names itself"] += 1; continue
            if norm(read_title) and norm(read_title) in revived:
                stats["skipped: a revival names it"] += 1; continue
            for target in targets:
                t_jur, _k, t_title, t_obs, t_ord = meta[target]
                key = (t_obs, t_ord, obs, ordinal, rel_path)
                if key in seen:
                    continue
                seen.add(key)
                stats["recordable"] += 1
                rows.append({"repealer_continued_by": continued.get(iid),
                             "repealed_observation_id": t_obs, "repealed_expression_ordinal": t_ord,
                             "repealing_observation_id": obs, "repealing_expression_ordinal": ordinal,
                             "repealing_source_block_id": block, "repealing_relative_path": rel_path,
                             "clause_text": c["clause"], "matched_title": t_title, "matched_year": c["year"],
                             "repealed_instrument_id": target, "repealing_instrument_id": iid})
    stats["instruments"] = len({r["repealed_instrument_id"] for r in rows})
    return rows, dict(stats)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--all", action="store_true", help="list every row, not the first fifteen")
    args = ap.parse_args()
    from nizam.storage.db import connect
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT to_regclass('statutory_repeal')")
        if cur.fetchone()[0] is None:
            print("migration 0066 is not applied"); return 1
        cur.execute("""SELECT i.id::text, i.jurisdiction::text, i.kind::text, i.short_title, i.year,
                              i.source_observation_id, i.expression_ordinal, i.display_title
                         FROM v_release_instrument r JOIN instrument i ON i.id=r.id""")
        instruments = cur.fetchall()
        cur.execute("""SELECT i.id::text, subpath(p.path,3)::text, p.first_block, v.text_en
                         FROM v_release_instrument r JOIN instrument i ON i.id=r.id
                         JOIN provision p ON p.instrument_id=i.id AND p.is_active AND nlevel(p.path) > 3
                         JOIN provision_version v ON v.provision_id=p.id
                        WHERE v.text_en ~* 'repealed' AND p.first_block IS NOT NULL""")
        provisions = cur.fetchall()
        cur.execute(LIST_CHILDREN_SQL)                       # (D-422) a repeal list's items, each a clause
        provisions += cur.fetchall()
        cur.execute("""SELECT v.text_en FROM v_release_instrument r JOIN instrument i ON i.id=r.id
                         JOIN provision p ON p.instrument_id=i.id AND p.is_active
                         JOIN provision_version v ON v.provision_id=p.id WHERE v.text_en ~* 'reviv'""")
        revival = [r[0] for r in cur.fetchall()]
        cur.execute("""SELECT as_made_instrument_id::text, consolidated_instrument_id::text
                         FROM v_consolidated_twin_current""")
        twins = frozenset(frozenset(r) for r in cur.fetchall())
        cur.execute("""SELECT i.id::text, i.jurisdiction::text, i.year, i.enacted_on::text, i.status::text
                         FROM v_release_instrument r JOIN instrument i ON i.id=r.id WHERE i.kind='ordinance'""")
        continued = {iid: why for iid, jur, year, enacted, status in cur.fetchall()
                     if (why := continued_ordinance(jur, year, enacted, status))}
        cur.execute(NOTIFIED_COMMENCEMENT_SQL)
        uncommenced = commencement_open(cur.fetchall())
        rows, stats = plan(instruments, provisions, revival, twins, continued, uncommenced)
        dated = {}
        for repealing in {r["repealing_instrument_id"] for r in rows}:
            cur.execute("""SELECT i.document_id, i.source_start_block_id FROM instrument i WHERE i.id=%s""",
                        (repealing,))
            doc, start = cur.fetchone()
            cur.execute("""SELECT string_agg(t.text, ' ' ORDER BY t.page_no, t.reading_order) FROM (
                             SELECT * FROM text_block t WHERE t.document_id=%s AND (%s::bigint IS NULL OR t.id >= %s)
                              ORDER BY t.page_no, t.reading_order LIMIT 40) t""", (doc, start, start))
            head = cur.fetchone()[0] or ""
            cur.execute("""SELECT coalesce(bool_or(v.text_en ~* 'come\\s+into\\s+force\\s+at\\s+once'), false)
                             FROM provision p JOIN provision_version v ON v.provision_id=p.id
                            WHERE p.instrument_id=%s AND p.is_active""", (repealing,))
            dated[repealing] = printed_commencement(head, cur.fetchone()[0])
        for r in rows:
            r["repealed_on"], r["repealed_on_basis"] = dated[r["repealing_instrument_id"]]
        stats["dated"] = sum(1 for r in rows if r["repealed_on"])
        print(json.dumps(stats, indent=1))
        written = 0
        if args.apply:
            for r in rows:
                cur.execute("""SELECT 1 FROM statutory_repeal WHERE repealed_observation_id=%s
                                 AND repealed_expression_ordinal=%s AND repealing_observation_id=%s
                                 AND repealing_expression_ordinal=%s AND repealing_relative_path=%s""",
                            (r["repealed_observation_id"], r["repealed_expression_ordinal"],
                             r["repealing_observation_id"], r["repealing_expression_ordinal"],
                             r["repealing_relative_path"]))
                if cur.fetchone():
                    continue
                cur.execute("""INSERT INTO statutory_repeal
                    (repealed_observation_id, repealed_expression_ordinal, repealing_observation_id,
                     repealing_expression_ordinal, repealing_source_block_id, repealing_relative_path, clause_text,
                     matched_title, matched_year, repealed_on, repealed_on_basis, assertion, method, evidence,
                     recorded_by)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'repealed',%s,%s,'tools/record_statutory_repeals.py')""",
                            (r["repealed_observation_id"], r["repealed_expression_ordinal"],
                             r["repealing_observation_id"], r["repealing_expression_ordinal"],
                             r["repealing_source_block_id"], r["repealing_relative_path"], r["clause_text"],
                             r["matched_title"], r["matched_year"], r["repealed_on"], r["repealed_on_basis"], METHOD,
                             json.dumps({"reviewer_type": "rule",
                                         "rule": "whole-enactment repeal in a released Act, or in a released "
                                                 "Ordinance the Constitution continues as permanent law (Art. 270A or "
                                                 "Art. 270AA, D-352); exact same-jurisdiction match, unique or the "
                                                 "linked twin texts of one law or the one of the clause's kind; no "
                                                 "qualifier; no revival",
                                         "repealer_continued_by": r["repealer_continued_by"],
                                         "repealing_instrument_id_at_record": r["repealing_instrument_id"],
                                         "repealed_instrument_id_at_record": r["repealed_instrument_id"]})))
                written += 1
        print(f"{'recorded' if args.apply else 'would record'} {written if args.apply else len(rows)} row(s)")
        jur = {i[0]: (i[1], i[3]) for i in instruments}
        for r in (rows if args.all else rows[:15]):
            print(f"  [{jur[r['repealed_instrument_id']][0]}] {r['repealed_on'] or 'undated'} "
                  f"{r['matched_title'][:60]!r} <- "
                  f"{jur[r['repealing_instrument_id']][1][:60]!r}: {r['clause_text'][:120]!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
