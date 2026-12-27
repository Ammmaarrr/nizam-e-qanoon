"""D-425: what a true statement of a rule can still leave out. T1 proves that what a claim says is in the law; it cannot
see a condition the claim never mentions. Three are read here from the cited line itself, never from a model:

  who    the law gives a right only to some ("the landlord of a building who is a widow, or a minor ..., may, by notice
         in writing"), and the claim gives it to everyone ("a landlord may give written notice")
  time   the line a claim quotes sets a time limit ("within such period not exceeding fifteen days of the receipt of
         the notice") that the reader is told nowhere

  after  the same section says what follows if the person does not comply ("Where the tenant has failed to deliver the
         possession under sub-section (1), the Controller shall, on application ..., order eviction")

None refuses an answer: the reader is shown the law's own words for what was left out (INV-1: record text).
"""
from __future__ import annotations

import re

from nizam.generation import t1

_GIVES = re.compile(r"\b(?:may|(?:shall|will)\s+be\s+(?:entitled|eligible|competent)|(?:is|are)\s+(?:entitled|eligible|competent))\b", re.I)
# the person the right is given to, then what narrows that person. "Any person who is aggrieved" narrows; "who" after a
# comma is read the same way: statutes print both
_PERSON = (r"(?:landlords?|tenants?|persons?|parent|workers?|workm[ae]n|employees?|employers?|wom[ae]n|wife|husband|m[ae]n|"
           r"child|minor|widow|citizens?|part(?:y|ies)|owners?|occupiers?|applicants?|complainants?|accused|debtors?|"
           r"creditors?|members?|voters?|candidates?|heirs?|purchasers?|sellers?|buyers?|consumers?|companies|company|"
           r"prisoners?|convicts?|taxpayers?|dealers?|licensees?|mortgagors?|mortgagees?|partners?|shareholders?)")
_NARROWED = re.compile(rf"\b((?:the|a|an|any|every|no|such)\s+(?:\w+\s+){{0,3}}?{_PERSON}\b(?:\s+(?:of|in|to)\s+(?:\w+\s+){{1,4}}?)?)"
                       r"\s*,?\s*((?:who|whose|being)\b.+)$", re.I | re.S)
# "An employee, other than the employee mentioned in section 2(h)(i), aggrieved by a final order ... may prefer an appeal"
_EXCLUDED = re.compile(rf"\b((?:the|a|an|any|every)\s+(?:\w+\s+){{0,2}}?{_PERSON}\b)\s*,?\s*((?:other\s+than|not\s+being|except)\b"
                       r"[^,;]{4,160})", re.I)
_SAYS_EXCEPT = re.compile(r"\b(?:other than|except|excluding|unless|not|no|apart from)\b", re.I)
_SMALL = frozenset("""who whose being is are was were has have had the a an any of or and to in by for his her its their
    such that this which as with on at from been not may shall be under other than where when case person said either
    any both within next""".split())
_LIMIT_WORDS = re.compile(
    r"\b(?:within|not\s+exceeding|not\s+(?:be\s+)?(?:later|earlier|less|more)\s+than|before\s+the\s+expir\w+\s+of|"
    r"at\s+least|after\s+the\s+expir\w+\s+of)\b(?P<rest>[^.;:]{0,90})", re.I)
_TERM_OF_PUNISHMENT = re.compile(r"\b(?:imprison\w*|punish\w*|sentence|rigorous|detention)\b[^.;:]{0,90}$", re.I)
_TIME_UNITS = ("hour", "day", "week", "month", "year")
_MEANS = re.compile(r"[\"\u201d\u2019']\s*(?:means|includes)\b", re.I)
_RULE = re.compile(r"\b(?:shall|may|must|is\s+to|are\s+to)\b", re.I)
_POINTS_ELSEWHERE = re.compile(r"\b(?:sub-?\s?)?(?:section|rule|article|clause|regulation)s?\s*\(?\w", re.I)
MAX_WORDS_SHOWN = 700


def _stems(text: str) -> set:
    return {w[:5] for w in re.findall(r"[a-z]{3,}", (text or "").lower()) if w not in _SMALL}


def tidy(text: str) -> str:
    """the record's words without the amendment brackets and their footnote numbers"""
    text = re.sub(r"\]\s?\d{1,3}(?=\])", "]", text)
    return " ".join(re.sub(r"\b\d{1,3}\s?\[|[\[\]]", "", text).split()).strip(" \"\u201c\u201d")


def _lines(text: str) -> list[tuple[int, int, str]]:
    """[(start, end, line)] of a record's text: each printed sub-section, clause or proviso"""
    out, at = [], 0
    for ln in (text or "").split("\n"):
        if ln.strip():
            out.append((at, at + len(ln), ln))
        at += len(ln) + 1
    return out


def _quoted_lines(answer, packet, kinds: tuple):
    """(claim, handle, line start, line, quotes in it) for every line a claim of these kinds quotes"""
    for b in answer.blocks:
        if b.kind not in kinds:
            continue
        for c in b.claims:
            for h in dict.fromkeys(q.handle for q in c.quotes):
                it = packet.item(h)
                if it.kind != "provision":
                    continue
                for a, z, ln in _lines(it.text):
                    qs = [q for q in c.quotes if q.handle == h and q.start < z and q.end > a]
                    if qs:
                        yield c, h, a, ln, qs


def holders(answer, packet, kinds: tuple) -> dict:
    """{claim_id: (handle, the law's words for who has the right)} where the claim gives to anyone what its quoted line
    gives to some"""
    out: dict = {}
    for c, h, _a, ln, _qs in _quoted_lines(answer, packet, kinds):
        if c.claim_id in out or not _GIVES.search(c.text):
            continue
        gives = [g for g in _GIVES.finditer(ln) if not re.search(r"\bas\s*$", ln[:g.start()], re.I)]
        g = next((g for g in gives if g.group(0).lower() == "may"), gives[0] if gives else None)
        if g is None:
            continue
        x = _EXCLUDED.search(ln[:g.start()])
        if x and not _SAYS_EXCEPT.search(c.text):
            out[c.claim_id] = (h, tidy(x.group(0)).rstrip(" ,;"))
            continue
        m = _NARROWED.search(ln[:g.start()])
        if not m:
            continue
        if _POINTS_ELSEWHERE.search(m.group(2)):
            continue                                       # "in respect of whose card an order under sub-section (1) ..."
        need = _stems(m.group(2)) - _stems(m.group(1))
        if len(need) < 2 or 2 * len(need & _stems(c.text + " " + (packet.question or ""))) >= len(need):
            continue
        words = tidy(m.group(1) + " " + m.group(2)).rstrip(" ,;")
        if len(words) <= MAX_WORDS_SHOWN:
            out[c.claim_id] = (h, words)
    return out


def times(answer, packet, kinds: tuple, shown: dict) -> list[tuple]:
    """[(handle, the law's words)]: the time limits of the lines the claims quote that the reader is not told. `shown`
    is {handle: the text shown on that section}: fifteen days to pay the rent is not fifteen days to reply"""
    out: list[tuple] = []
    for _c, h, _a, ln, _qs in _quoted_lines(answer, packet, kinds):
        said = t1.quantities(shown.get(h, ""))
        told, bare = {q for q in said if q[1] in _TIME_UNITS}, {q[0] for q in said if q[1] is None}
        for part in re.split(r"(?<=[;:])\s+(?=[\"\u201c(]*(?:provided|and|or)\b)|(?<=\.)\s+(?=[A-Z])", ln, flags=re.I):
            if _MEANS.search(part) or not _RULE.search(part):       # a definition or an illustration sets nobody a limit
                continue
            for m in _LIMIT_WORDS.finditer(part):
                if _TERM_OF_PUNISHMENT.search(part[:m.start()]):
                    continue
                qs = {q for q in t1.quantities(m.group("rest")) if q[1] in _TIME_UNITS}
                if not qs or any(q in told or q[0] in bare for q in qs):
                    continue
                text = tidy(part)
                if len(text) <= MAX_WORDS_SHOWN and (h, text) not in out:
                    out.append((h, text))
    return out


_SUB = re.compile(r"^\W{0,3}(?:\d{1,3}[A-Z]?\.[^()]{0,80})?\((\d{1,2}[A-Z]?)\)")
_IF_NOT = re.compile(r"\b(?:fail(?:s|ed|ure)?|refus(?:es|ed|al)|neglects?|does\s+not|do\s+not|has\s+not|is\s+not)\b", re.I)


def after(answer, packet, kinds: tuple) -> list[tuple]:
    """[(handle, the law's words)]: a sub-section no claim quotes that says what follows when the sub-section a claim
    rests on is not complied with"""
    quoted: dict[str, set] = {}
    subs: dict[str, dict] = {}
    for _c, h, _a, ln, _qs in _quoted_lines(answer, packet, kinds):
        m = _SUB.match(ln)
        quoted.setdefault(h, set()).add(ln)
        if m and _GIVES.search(ln):
            subs.setdefault(h, {})[m.group(1)] = True
    out = []
    for h, ns in subs.items():
        for _a, _z, ln in _lines(packet.item(h).text):
            m = _SUB.match(ln)
            if ln in quoted[h] or not m or m.group(1) in ns or not _RULE.search(ln):
                continue
            head = re.split(r"\b(?:shall|may)\b", ln, maxsplit=1)[0]
            if _IF_NOT.search(head) and any(re.search(rf"\bsub-?\s?section\s*\({n}\)", ln, re.I) for n in ns) \
                    and len(tidy(ln)) <= MAX_WORDS_SHOWN:
                out.append((h, tidy(ln)))
    return out
