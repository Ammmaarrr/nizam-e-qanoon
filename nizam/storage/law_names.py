"""What a reader types to find a law in the Library: its short name, a section of it, or a Code's Order and Rule (D-455).

"crpc", "PPC 302", "qanun e shahadat", "Order VII Rule 11 CPC". The names are the recorded ones (citations.ALIASES, the
reviewed law_alias rows) and every law and unit comes back from the database: nothing is made up (INV-1). A browse aid for
the Library and the citation box; the retrieval and the judgment linker read `citations` as before.
"""
from __future__ import annotations

import re

from nizam.storage import citations as C

_ORDER = re.compile(r"\b(?:orders?|o\.)\s*(?P<order>[ivxl]{1,7}|\d{1,2})(?:-?(?P<letter>[a-z]))?\s*[,.]?\s*(?:rules?|r\.?)\s*"
                    r"(?P<rule>\d{1,3}(?:\s?-?\s?[a-z](?![a-z]))?)\s*(?P<subs>(?:\(\s*[0-9a-z]{1,4}\s*\)\s*)*)", re.I)
_CPC = re.compile(r"(?<![\w])(?:c\.?\s?p\.?\s?c\b\.?|(?:code of civil procedure|civil procedure code))", re.I)
_OTHER_LAW = re.compile(r"\b(?:Act|Ordinance|Rules,?\s+\d{4}|Supreme Court Rules|High Court Rules)\b", re.I)
_WORD = re.compile(r"[^\W_]+")


def words(text: str) -> list[str]:
    """the words of a typed name, lower case, with every mark between them dropped"""
    return [w for w in _WORD.findall((text or "").lower()) if w != "the"]


def _roman(n: int) -> str:
    out = ""
    for value, mark in ((50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= value:
            out, n = out + mark, n - value
    return out


def order_and_rule(text: str) -> tuple[str, str, list[str]] | None:
    """('ORDER VII', '11', ['d']) for 'O. 7 R. 11(d)'; None when the text names another law than the Civil Procedure Code"""
    m = _ORDER.search(text or "")
    if not m or _OTHER_LAW.search(text) and not _CPC.search(text):
        return None
    number = m.group("order")
    number = _roman(int(number)) if number.isdigit() else number.upper()
    letter = f"-{m.group('letter').upper()}" if m.group("letter") else ""
    return (f"ORDER {number}{letter}", re.sub(r"[\s-]", "", m.group("rule")).upper(),
            re.findall(r"\(\s*([0-9a-z]{1,4})\s*\)", m.group("subs"), re.I))


def rule_citations(text: str) -> list:
    """[Citation] of the Civil Procedure Code's Order and Rule a question names ('Order VI Rule 17 CPC'), for `resolve_rule`.
    The citation grammar reads sections and Articles only, and the judgment linker keeps it as it is"""
    at, m = order_and_rule(text), _ORDER.search(text or "")
    if not at or C.find(m.group(0)):
        return []
    end = m.end()
    tail = re.match(r"[\s,]*(?:of\s+(?:the\s+)?)?(?:" + _CPC.pattern + r")[\s,]*(?:1908|,\s*1908)?", text[end:], re.I)
    end += tail.end() if tail else 0
    return [C.Citation(raw=text[m.start():end].strip(), label=at[1], subs=at[2], law="cpc", order=at[0], start=m.start(), end=end)]


def resolve_rule(session, cit):
    got = unit_named(session, cit.raw)
    if got:
        cit.resolved_unit, cit.resolved_law = got
    else:
        cit.unresolved = "not_found"
    return cit


def _laws(session, name: str) -> list[tuple[str, str]]:
    """[(instrument id, title)] of the law a short or reviewed name means, its copies after it; [] for any other text"""
    if name in C.ALIASES:
        title, places = C.ALIASES[name]
    else:
        known = session.law_alias(C.law_key(name))
        if not known:
            return []
        title, places = known
    found = [(i, t) for i, t, _n in session.instruments_titled(title, 10, places) if not re.search(r"amend", t, re.I)]
    return [x for x in found if C.same_law(found[0][1], x[1])]


def laws_named(session, text: str) -> list[str]:
    """instrument ids of the law a typed text names by a short name, alone ('crpc') or with a unit ('ppc 302')"""
    bare = " ".join(words(text))
    names = [C._alias_key(text.strip()), C._ALIAS_WORDS.get(bare), bare]
    names += [c.law for c in C.find(text)]
    if order_and_rule(text):
        names.append("cpc")
    for name in names:
        got = _laws(session, name) if name else []
        if got:
            return [i for i, _t in got]
    return []


def unit_named(session, text: str):
    """(unit, its law's title) of the section, Article, or Order and Rule a text names; None when it names none that is held"""
    at = order_and_rule(text)
    if at:
        order, rule, subs = at
        for instrument, title in _laws(session, "cpc"):
            session.cur.execute("""
                SELECT r.id::text, r.path::text, r.instrument_id::text
                  FROM provision o JOIN provision r ON r.parent_id = o.id AND r.is_active
                 WHERE o.instrument_id = %s AND o.is_active AND o.kind = 'order'
                   AND upper(regexp_replace(o.label, '[[:space:]]+', ' ', 'g')) = %s
                   AND upper(regexp_replace(r.label, '[^0-9A-Za-z]', '', 'g')) = %s
                 ORDER BY r.kind::text = 'clause' DESC, r.ordinal LIMIT 1""", (instrument, order, rule))
            row = session.cur.fetchone()
            if row:
                from nizam.storage.unit_search import Unit
                unit = Unit(*row)
                return (session.child_by_label(unit, subs) if subs else unit), title
        return None
    for cit in C.find(text):
        cit = C.resolve(session, cit)
        if cit.resolved_unit:
            return cit.resolved_unit, cit.resolved_law
    return None
