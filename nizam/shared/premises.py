"""The kind of premises a letting question or a judgment is about: a home, or a shop or commercial building (D-445).

Rent law gives the two different grounds. The Cantonments Rent Restriction Act, 1963 lets a landlord ask for a home for
himself or a member of his family, and for a commercial building only for his own use, so a judgment that refused a shop
owner his children's need says nothing against the landlord of a house. Words only; where they do not decide, None.
"""
from __future__ import annotations

import re

TRADE = re.compile(r"\b(?:shops?|commercial|non-?\s?residential|godowns?|warehouses?|business\s+premises)\b", re.I)
HOME = re.compile(r"\b(?:houses?|homes?|flats?|apartments?|dwellings?|residences?|(?<!non-)(?<!non )residential)\b", re.I)
LETTING = re.compile(r"\b(?:landlords?|landlady|tenants?|tenanc\w+|rent(?:ed|al)?|leased?|evict\w*|eject\w*)\b", re.I)


def kind(text: str | None) -> str | None:
    """"trade" or "home" where the words name only one of them"""
    trade, home = bool(TRADE.search(text or "")), bool(HOME.search(text or ""))
    return None if trade == home else "trade" if trade else "home"


def asked(question: str | None) -> str | None:
    """the kind a question about letting names; None for any other question"""
    return kind(question) if LETTING.search(question or "") else None


def judged(paragraphs) -> str | None:
    """a judgment's kind: that of its first paragraph (in the order given, its opening first) that names only one"""
    return next((k for k in map(kind, paragraphs) if k), None)
