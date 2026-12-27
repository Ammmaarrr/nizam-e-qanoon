"""The lists a law prints, read from its served words (D-424): the line that opens one and every item under it.

    lists_in(text) -> (PrintedList(opener, items, tail, start, end), ...)

An answer that says a tenant can be evicted for unpaid rent, from a section that prints seven grounds, is true and
incomplete. A model asked for "all of them" can miss one; the record cannot. So the list shown to a reader is always
the law's own, whole, in its order, read here and never written by a model (INV-1).

`text` is a unit as assembly renders it: one line per node, "(vii) the landlord requires ...". A clause's own
sub-clauses are often stored beside it instead of under it (2,280 times in 865 laws, D-423), so the nesting is read
from the labels: "(iii) ... without the written consent of the landlord—" is followed by (a), (b), (c), then (iv).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_OPEN = re.compile(r"[\u2014\u2013:_-]\W*$")
_ITEM = re.compile(r"^\W{0,4}\((\w{1,5}(?:-\w{1,2})?)\)\s*")
_DEAD = re.compile(r"^\W*(?:\(\w{1,5}(?:-\w{1,2})?\)\s*)?[\[\]\d*\s.\u2014-]*(?:omitted|repealed|deleted)?\W*$", re.I)
_ROMAN = re.compile(r"^(?=[ivxl])(?:x{0,3})(?:ix|iv|v?i{0,3})$|^x?l(?:ix|iv|v?i{0,3})$")
# sub-sections under a bare heading ("13. Repeal and saving.\u2014 (1) ... (2) ...") are not alternatives of one rule
_SAYS = re.compile(r"\b(?:shall|may|must|is|are|was|has|have|be|means?|includes?|following|any|every|no|where|when|if)\b", re.I)
# "(i) the Leased Area of Baluchistan, see the Leased (Laws) Order, 1950 (G. G. O. 3 of 1950)": a page's footnote
_FOOTNOTE = re.compile(r"\bsee\b.{0,160}\bG\.\s?G\.\s?O\.", re.I | re.S)
# "... from its operation. 1This Ordinance was enacted ...": the page's footnote run on after the last words
_RUN_IN_NOTE = re.compile(r"\s\d{1,2}(?:It\s+was|This\s+(?:Act|Ordinance|Order)\s+was|Subs(?:\.|tituted)|Ins(?:\.|erted)|"
                          r"Added\b|Omitted\b|For\s+(?:the\s+)?(?:statement|previous)).*$", re.S)
_VALUE = {"i": 1, "v": 5, "x": 10, "l": 50}


@dataclass(frozen=True)
class Item:
    depth: int                       # 0 for an item of the list itself, 1 for a sub-item, ...
    label: str                       # as printed, without brackets
    text: str                        # the record's words after the label, amendment marks removed
    start: int
    end: int


@dataclass(frozen=True)
class PrintedList:
    opener: str
    items: tuple                     # Item, printed order; an omitted item ("(i) ****]") is not one
    tail: tuple                      # what the law prints after the items and still says of all of them
    start: int
    end: int

    def holds(self, a: int, b: int) -> bool:
        return self.start <= a and b <= self.end


def clean(text: str) -> str:
    """a record's words without the marks an amendment leaves in print ('2[the Punjab]', '[****]'); no word changes"""
    text = re.sub(r"_{2,}", "\u2014", text)
    text = re.sub(r"\]\s?\d{1,3}(?=\])", "]", text)
    text = re.sub(r"\b\d{1,3}\s?\[|[\[\]]|\*(?:\s*\*)+|(?<=\s)\*(?=\s)", "", text)
    text = _RUN_IN_NOTE.sub("", text)
    text = re.sub(r"\s*[\"\u201c\u201d:]{2,}\s*(?=provided\b)", ": ", text, flags=re.I)
    return re.sub(r"\s+([,.;:])", r"\1", " ".join(text.split()))


def _roman(s: str) -> int | None:
    if not _ROMAN.match(s):
        return None
    n = 0
    for a, b in zip(s, s[1:] + " "):
        v = _VALUE[a]
        n += -v if _VALUE.get(b, 0) > v else v
    return n


def _values(label: str) -> dict:
    """what a label counts as, in each style it could be: 'i' is roman 1 and letter 9"""
    lab = label.lower().split("-")[0]
    if lab.isdigit():
        return {"num": int(lab)}
    m = re.match(r"^(\d+)[a-z]+$", lab)
    if m:
        return {"num": int(m.group(1))}
    out = {}
    if (r := _roman(lab)) is not None:
        out["roman"] = r
    if len(set(lab)) == 1 and lab.isalpha():
        out["letter"] = ord(lab[0]) - 96 + 26 * (len(lab) - 1)
    elif re.match(r"^[a-z]{2}$", lab):
        out["letter"] = ord(lab[0]) - 96
    return out


class _Level:
    def __init__(self, label: str):
        self.last = _values(label)

    def after(self, label: str) -> int:
        """how a label follows this level's last: 2 the next one, 1 a later one ((d) after an omitted (c)) or an
        inserted one ((aa) after (a)), 0 not of this level"""
        now, best = _values(label), 0
        for style, v in now.items():
            if style in self.last:
                d = v - self.last[style]
                best = max(best, 2 if d == 1 else 1 if (1 < d <= 4 or (d == 0 and len(label) > 1)
                                                        or (style == "letter" and len(label) == 2 and d > 20)) else 0)
        return best

    def take(self, label: str) -> None:
        now = _values(label)
        both = {k: v for k, v in now.items() if k in self.last}
        self.last = both or now


def _lines(text: str) -> list[tuple[int, int, str]]:
    out, at = [], 0
    for raw in (text or "").split("\n"):
        body = raw.strip()
        if body:
            s = at + raw.index(body)
            out.append((s, s + len(body), body))
        at += len(raw) + 1
    return out


def _resumes(rows, j: int, level: _Level) -> bool:
    """does the list go on after a (i) or (a) that no dash announced? If not, that line begins something else"""
    for _a, _b, ln in rows[j:]:
        m = _ITEM.match(ln)
        if m and level.after(m.group(1)) == 2 and 1 not in _values(m.group(1)).values():
            return True
    return False


def lists_in(text: str) -> tuple:
    rows = _lines(text)
    out, k = [], 0
    while k < len(rows):
        s, _e, line = rows[k]
        nxt = _ITEM.match(rows[k + 1][2]) if k + 1 < len(rows) else None
        if not (_OPEN.search(line) and nxt and 1 in _values(nxt.group(1)).values()):
            k += 1
            continue
        own = _ITEM.match(line)
        outer = _Level(own.group(1)) if own else None
        levels = [_Level(nxt.group(1))]
        levels[0].last = {st: v for st, v in _values(nxt.group(1)).items() if v == 1}
        items, tail, prev_open, j = [], [], False, k + 1
        while j < len(rows):
            a, b, ln = rows[j]
            m = _ITEM.match(ln)
            if not m:
                low = ln[:1].islower() or re.match(r"^\W*provided\b", ln, re.I)
                if low or re.match(r"^\W*explanation\b", ln, re.I):
                    j += 1
                    if _DEAD.match(ln):
                        continue
                    words = [clean(ln)]
                    if _OPEN.search(ln):                # a proviso with a list of its own: whole, or not at all
                        own_items, sub = [], None
                        while j < len(rows) and (im := _ITEM.match(rows[j][2])):
                            lb = im.group(1)
                            if sub is None:
                                if 1 not in _values(lb).values():
                                    break
                                sub = _Level(lb)
                                sub.last = {st: v for st, v in _values(lb).items() if v == 1}
                            elif sub.after(lb):
                                sub.take(lb)
                            else:
                                break
                            own_items.append(clean(rows[j][2]))
                            j += 1
                        if not own_items:
                            continue
                        words += own_items
                    tail.append(" ".join(words))
                    continue
                break
            if _FOOTNOTE.search(ln):
                j += 1
                continue
            lab = m.group(1)
            if j > k + 1:
                fit = [(lv.after(lab), d) for d, lv in enumerate(levels)]
                best = max(fit, key=lambda x: (x[0], x[1]))
                ends = outer.after(lab) if outer is not None else 0
                starts = 1 in _values(lab).values()
                if starts and prev_open and best[0] < 2:
                    levels.append(_Level(lab))
                    levels[-1].last = {st: v for st, v in _values(lab).items() if v == 1}
                elif best[0] and best[0] >= ends:
                    levels = levels[:best[1] + 1]
                    levels[-1].take(lab)
                elif ends or outer is None or "num" in _values(lab):
                    break                               # the next sub-section, not an item
                elif starts and _resumes(rows, j + 1, levels[-1]):
                    levels.append(_Level(lab))
                    levels[-1].last = {st: v for st, v in _values(lab).items() if v == 1}
                else:
                    break
            if tail and items:                          # words between items belong to the item before them
                last = items[-1]
                items[-1] = Item(last.depth, last.label, " ".join([last.text, *tail]), last.start, a - 1)
                tail = []
            if not _DEAD.match(ln):
                items.append(Item(len(levels) - 1, lab, clean(ln[m.end():]), a, b))
            prev_open = bool(_OPEN.search(ln))
            j += 1
        heading_only = nxt.group(1).isdigit() and not _SAYS.search(re.sub(r"^\W*\w{1,5}\.\s*", "", line))
        if sum(1 for i in items if i.depth == 0) >= 2 and not heading_only:
            out.append(PrintedList(clean(line), tuple(items), tuple(tail), s, rows[j - 1][1]))
        k = max(j, k + 1)
    return tuple(out)


def one_line(p: PrintedList) -> str:
    """the list as one run of the law's words, for a check or a prompt"""
    return " ".join([p.opener, *(f"({i.label}) {i.text}" for i in p.items), *p.tail])
