"""What a law applies to, and how an application under it is heard (D-424): two things every answer from a law stands
on, and which a search for the question's own words often misses.

"Can my landlord in Karachi evict me without notice?" finds ss. 13, 14 and 15 of the Sind Rented Premises Ordinance,
1979. The answer is incomplete without s. 3 (premises in an urban area, not those a government owns) and s. 19 (the
Controller sends the tenant a notice to reply). Neither says "evict" or "landlord".

Everything here reads the law's own heading and words; no law, subject or section is named. Assembly uses it to bring
the units in, the reply uses the same functions to find the lines to show.
"""
from __future__ import annotations

import re

from nizam.shared.printed_list import clean, lists_in, one_line

FRAME_LAWS = 5              # governing laws framed, best ranked first
APPLIES_PER_LAW = 2
PROCEDURE_LAWS = 5
PROCEDURE_PER_LAW = 2
SMALL_LAW = 120             # units: a longer law (a Code) has many procedures; only one naming the governing unit is its
FRAME_CHARS = 9000          # added to the evidence budget for these units, so they displace nothing
MAX_LINE = 900

# the heading of a section that says what the law reaches. Not "Application for registration", not "Application of fines"
APPLIES_HEADING = (r"\mextent\M|\mapplicability\M|^\W*(application|scope|exemptions?|power (to|of) exempt(ion)?)\W*$|"
                   r"\mapplication and\M|, application\M|application of (the |this )?(act|ordinance|order|law)\W*$|"
                   r"^\W*application of (the )?[a-z() ]{3,50} law\W*$|"
                   r"(act|ordinance|order|law) (not )?to apply|not to apply to (certain )?(buildings|premises|persons|land)")
PROCEDURE_HEADING = (r"^\W*procedure\M|procedure (and powers?|of|for|before|on)\M|powers? and procedure|"
                     r"\mwritten reply\M|leave to (contest|defend)|\mnotice to\M|\mhearing\M|appearance of parties|"
                     r"(issue|service) of (notice|summons)|filed with (the )?(controller|tribunal|court)")

_EXTENDS = re.compile(r"\bextends?\s+to\b", re.I)
_LIMITED = re.compile(r"\bexcept\w*\b|\bother\s+than\b|\bappl(?:y|ies)\s+to\b|\bexclud\w+\b", re.I)
_WHOLE = re.compile(r"\bwhole\s+of\b", re.I)
# "It extends to ...", "This Act shall apply to ...", "Nothing in this Act applies to ...", "all premises ... shall be
# subject to the provisions of this Ordinance", "Government may ... exclude ... from operation of ..."
_SCOPE = re.compile(
    r"^\W*(?:\(\w{1,4}\)\s*)?(?:[\w\s]{0,60}\.\s*)?(?:it|this\s+(?:act|ordinance|order|law))\s+(?:shall\s+)?(?:also\s+)?(?:not\s+)?"
    r"(?:extends?|appl(?:y|ies))\s+(?:only\s+)?(?:to|in|within|throughout)\b"
    r"|\bshall\s+be\s+subject\s+to\s+the\s+provisions\s+of\s+this\b"
    r"|\bnothing\s+(?:contained\s+)?in\s+this\s+(?:act|ordinance|order|law)\s+(?:shall\s+)?appl(?:y|ies)\b"
    r"|\bprovisions\s+of\s+this\s+(?:act|ordinance|order|law)\s+shall\s+not\s+apply\b"
    r"|\bgovernment\s+may\b.{0,220}\b(?:exclude|exempt|not\s+apply)\b"
    # D-447: "in all questions regarding succession ... the rule of decision, where the parties are Muslims, shall be ..."
    r"|\bin\s+(?:all\s+)?questions\s+regarding\b.{0,700}\brule\s+of\s+decision\b", re.I | re.S)

# D-447: a Part or Chapter with its own reach. "This Part shall not apply ... to the property of any Hindu, Muslim, ..."
# (Succession Act, 1925, s. 29) governs every section of that Part, and none of them says so. DIVISION_TEXT is the same
# rule for the database's regex
DIVISION_TEXT = (r"\m(nothing\s+(contained\s+)?in\s+this\s+(part|chapter)|((the\s+)?provisions\s+of\s+)?this\s+(part|chapter))"
                 r"\s+shall\s+((not|also|only)\s+)*apply\M")
_DIVISION = re.compile(r"\b(?:nothing\s+(?:contained\s+)?in\s+this\s+(part|chapter)|(?:(?:the\s+)?provisions\s+of\s+)?this\s+"
                       r"(part|chapter))\s+shall\s+(?:(?:not|also|only)\s+)*apply\b", re.I)
DIVISIONS_PER_LAW = 2
_PROC = re.compile(
    r"\b(?:issue|serve|give|send|cause)\w*\b[^.;]{0,80}\b(?:notice|summons)\b|\bopportunity\s+(?:of|to)\s+(?:be(?:ing)?\s+)?"
    r"(?:hear|show|heard|defend)\w*|\bshow\s+cause\b|\bwritten\s+(?:reply|statement|defence)\b|"
    r"\bleave\s+to\s+(?:contest|defend)\b|\bappl(?:y|ication)\s+for\s+leave\b", re.I)
_TRIGGER = re.compile(r"\b(?:application|complaint|petition|plaint|claim|proceedings?|summons|notice)\b", re.I)
FORUMS = ("controller", "tribunal", "commissioner", "collector", "magistrate", "registrar", "ombudsman", "commission",
          "authority", "council", "board", "judge", "officer", "court")
_FORUM = re.compile(rf"\b({'|'.join(FORUMS)})\b", re.I)
_DEAD = re.compile(r"^\W*(?:\(\w{1,5}\)\s*)?[\[\]\d*\s.]*(?:omitted|repealed)?\W*$", re.I)


def _parts(text: str, says) -> list[str]:
    """the lines of a unit that `says` accepts, in the law's words: a line that opens a list with its whole list, an
    item of one as its whole list; a line cut from its list would say something the law does not"""
    lists = lists_in(text)
    out: list[str] = []
    at = 0
    for raw in (text or "").split("\n"):
        s, at = at, at + len(raw) + 1
        line = clean(raw)
        if not line or _DEAD.match(line) or not says(line):
            continue
        held = next((p for p in lists if p.start <= s + len(raw) - len(raw.lstrip()) < p.end), None)
        if held is not None:
            line = one_line(held)
        elif re.search(r"[\u2014\u2013-]\W*$", line):
            continue
        line = re.sub(r"\s*:\W*$", ".", line)              # its proviso was omitted by an amendment: nothing follows
        if len(line) <= MAX_LINE and line not in out:
            out.append(line)
    return out


def _is_scope(x: str) -> bool:
    if not _SCOPE.search(x) or re.search(r"\bhave\s+the\s+meaning", x, re.I):
        return False
    # "It extends to the whole of Pakistan" says nothing a reader of that place needs
    return not (_EXTENDS.search(x) and _WHOLE.search(x)) or bool(_LIMITED.search(x))


def scope_lines(text: str) -> list[str]:
    """the lines of a unit that say what the law reaches or leaves out"""
    return _parts(text, _is_scope)


def division_lines(text: str) -> list[tuple]:
    """[('part' | 'chapter', line)]: the lines that say what the Part or Chapter they stand in reaches or leaves out"""
    out = []
    for line in _parts(text, lambda x: bool(_DIVISION.search(x))):
        m = _DIVISION.search(line)
        if m:
            out.append(((m.group(1) or m.group(2)).lower(), line))
    return out


def procedure_lines(text: str) -> list[str]:
    """the lines that say what the deciding body does with an application, and the chance to answer it"""
    return _parts(text, lambda x: bool(_PROC.search(x) and (_TRIGGER.search(x))))


def forums(text: str) -> set[str]:
    return {m.lower() for m in _FORUM.findall(text or "")}


def procedure_score(text: str, names_governing: bool, asked_hits: int, governing_forums: set) -> tuple | None:
    """sort key of a procedure unit (smaller first), or None when it is not the governing rule's: it must say how a body
    hears a matter, and the same body where the rule names one ("Grounds for eviction" may name none)"""
    got = procedure_lines(text)
    body = forums(" ".join(got))
    if not body or (governing_forums and not body & governing_forums):
        return None
    return (not names_governing, -asked_hits, -sum(len(_PROC.findall(x)) for x in got))
