"""One citation form for the whole server, from database records only (INV-1; D-070, moved here by D-455).

'Code of Criminal Procedure, 1898, s. 497(1)'; 'Constitution of Pakistan, Art. 25'; 'Code of Civil Procedure, 1908, Order VII,
Rule 11(d)'; '..., Third Schedule'. `citation` composes the form from recorded kinds and labels; `unit_citations` reads the
chain from a unit up to its section, Article or Order, so that a sub-section is never cited without its section.
"""
from __future__ import annotations

import re

from nizam.storage.library_read import render_citation
from nizam.storage.linking import roman as _roman
from nizam.storage.unit_search import OUTER_KINDS, UNIT_KINDS

_RULE_NUMBER = re.compile(r"\d+\s?-?\s?[A-Za-z]{0,2}$")


def tidy(label: str) -> str:
    lab = " ".join((label or "").split())
    if lab.isupper():
        lab = " ".join(w if _roman(w) else w.capitalize() for w in lab.split())
    return lab


def unit_head(kind: str, label: str, law_kind: str | None = None) -> str:
    """a unit as prose names it ('Section 4', 'Article 25' -- a constitution's sections are Articles, D-070)"""
    lab = " ".join((label or "").split())
    if kind == "section":
        return f"Article {lab}" if law_kind == "constitution" else f"Section {lab}"
    if kind == "article":
        return f"Article {lab}"
    if kind == "order":
        return tidy(lab) if lab.lower().startswith("order") else f"Order {lab}"
    if kind in OUTER_KINDS:
        lab = re.sub(r"^\d+(?=[A-Za-z])", "", lab)        # a footnote marker glued to 'Schedule' ('19Schedule')
        return tidy(lab) if re.search(r"[A-Za-z]{3}", lab) else f"{kind.capitalize()} {lab}".strip()
    return lab


def citation(unit_kind: str, unit_label: str, title: str, chain=(), year: int | None = None,
             law_kind: str | None = None) -> str | None:
    """the server's citation form (nizam.storage.library_read.render_citation, D-070), from records only (INV-1):
    'Punjab ... Act, 2021, s. 2(1)(e)'; 'Constitution of ..., Art. 25'; '..., Order XXI'; '..., Third Schedule'.
    The labels below the unit follow it: sub-sections and clauses in brackets, then ', proviso' or ', Explanation 1'. An
    Order's own numbered units are its Rules ('Order VII, Rule 11(d)', D-455). None without a title or label, never guessed."""
    brackets, tail, rule = "", "", ""
    for at, (kind, label) in enumerate(chain):
        lab = " ".join((label or "").split())
        if kind in ("subsection", "clause", "subclause") and lab:
            if unit_kind == "order" and at == 0 and kind == "clause" and _RULE_NUMBER.match(lab):
                rule = f", Rule {lab}"
            else:
                brackets += f"({lab})"
        elif kind == "proviso":
            tail += ", proviso"
        elif kind in ("explanation", "illustration") and lab:
            tail += f", {lab}"
    lab = " ".join((unit_label or "").split())
    if unit_kind in ("section", "article", "preamble", "notification"):
        out = render_citation(title, year, unit_kind, (lab + brackets) if lab else lab, law_kind)
        return out + tail if out else None
    if not title or not lab:
        return None
    name = title.strip().rstrip(".")
    if year and str(year) not in name:
        name = f"{name}, {year}"
    return f"{name}, {unit_head(unit_kind, unit_label, law_kind)}{rule}{brackets}{tail}"


def unit_citations(cur, provision_ids: list[str]) -> dict[str, str | None]:
    """{unit id: its citation}, each read up to the section, Article, Order or Schedule it stands in. `cur` may return
    tuples or dicts. The law's name is its clean recorded title."""
    if not provision_ids:
        return {}
    rows = cur.execute("""
        WITH RECURSIVE up AS (
            SELECT p.id AS unit, p.id, p.parent_id, p.kind::text AS kind, p.label, p.instrument_id, 0 AS depth
              FROM provision p WHERE p.id = ANY(%s::uuid[])
            UNION ALL
            SELECT u.unit, p.id, p.parent_id, p.kind::text, p.label, p.instrument_id, u.depth + 1
              FROM up u JOIN provision p ON p.id = u.parent_id
             WHERE u.kind <> ALL(%s) AND u.depth < 12)
        SELECT u.unit::text, u.kind, u.label, u.depth, coalesce(nullif(i.display_title, ''), i.short_title) AS title,
               i.year, i.kind::text AS law_kind
          FROM up u JOIN instrument i ON i.id = u.instrument_id ORDER BY u.unit, u.depth""",
                       (list(provision_ids), list(UNIT_KINDS + OUTER_KINDS))).fetchall()
    chains: dict[str, list] = {}
    for r in rows:
        r = list(r.values()) if isinstance(r, dict) else r
        chains.setdefault(r[0], []).append(r[1:])
    out = {}
    for unit, chain in chains.items():
        kind, label, _, title, year, law_kind = chain[-1]
        if kind in UNIT_KINDS + OUTER_KINDS:
            out[unit] = citation(kind, label, title, [(k, lab) for k, lab, *_ in reversed(chain[:-1])], year, law_kind)
        else:                                              # a Part, a Chapter, or a unit outside any section
            kind, label, _, title, year, law_kind = chain[0]
            out[unit] = render_citation(title, year, kind, label, law_kind)
    return out
