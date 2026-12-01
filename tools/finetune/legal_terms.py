"""legal_terms.py : does an answer speak Pakistan's legal language? (D-233; owner, 1 Dec 2026)

A claim that paraphrases "gratification" as "a payment", "cognizable" as "serious", or "khula" as "divorce" loses the
law's meaning: the term is what a lawyer, a court and the statute book use. The measure:

  term retention = of the legal terms in a claim's quoted words, the share the claim itself keeps.

The legal terms are:
  - the terms the packet's own definitions define ("public servant", "gratification", "occupier"), read from their
    opening words, so every law brings its own vocabulary; and
  - LEXICON: words of Pakistani legal practice that the statute book prints and people meet (Penal Code and Qanun-e-
    Shahadat terms, Hudood and qisas/diyat vocabulary, family law, land revenue, procedure). A word is listed only
    because the law uses it; whether a provision says it is read from the provision, never assumed.

Used by grading.grade (Grade.terms_kept / terms_seen): selection prefers, among clean replies, the one that keeps more
(select_examples.py), and the tuned-against-base comparison reports it (FINETUNE-PLAN §5).
"""
from __future__ import annotations

import re

# comma-separated terms; a phrase is one term. "will" (testament) is left out: it is an auxiliary far more often.
LEXICON = """
cognizable, non-cognizable, bailable, non-bailable, compoundable, non-compoundable, cognizance, offence,
qatl, qatl-i-amd, qatl-i-khata, qatl shibh-i-amd, qisas, diyat, arsh, daman, ta'zir, tazir, hadd, hudood, zina, qazf,
public servant, gratification, abetment, criminal breach of trust, cheating, dishonestly, fraudulently,
first information report, FIR, challan, charge sheet, remand, bail, surety, bond, warrant, summons, proclamation,
attachment, acquittal, conviction, sentence, fine, imprisonment, rigorous imprisonment, simple imprisonment,
court martial, court-martial,
decree, plaint, written statement, suit, appeal, revision, review, execution, injunction, ex parte, stay order,
limitation, period of limitation, pre-emption, shufa, haq shufa,
nikah, talaq, khula, mehr, dower, dowry, iddat, maintenance, guardian, custody, hizanat,
waqf, mutawalli, wasiyyat, inheritance, legal heir, succession certificate,
mutation, jamabandi, khasra, khatauni, girdawari, patwari, tehsildar, mukhtiarkar, naib tehsildar, revenue officer,
zakat, ushr,
tribunal, adjudicating authority, competent authority, prescribed, notified, notification
"""
# longer terms first, so "public servant" is found before any shorter term inside it
LEXICON_TERMS = tuple(sorted({t.strip().lower() for t in LEXICON.replace("\n", " ").split(",") if t.strip()},
                             key=lambda t: (-len(t.split()), -len(t), t)))
_DEFINED = re.compile(r"[\"“”‘’']([^\"“”‘’']{2,80})[\"“”‘’']\s*(?:,\s*)?(?:or\s+[\"“”‘’'][^\"“”‘’']{2,80}[\"“”‘’']\s*)?"
                      r"(?:means|includes|include|shall mean|shall include|has the (?:same )?meaning)", re.I)
_QUOTED = re.compile(r"[\"“”‘’']([^\"“”‘’']{2,80})[\"“”‘’']")


def defined_terms(text: str) -> tuple[str, ...]:
    """the terms a definition defines, from its opening words; () when none can be read"""
    head = (text or "")[:400]
    m = _DEFINED.search(head)
    return tuple(t.strip() for t in _QUOTED.findall(head[: m.end()]) if t.strip()) if m else ()


# a law defines everyday words for its own purposes ("person", "Government", "board"); keeping such a word is not
# legal language, so a defined term on this list is not counted (measured on pilot3: these were most of the misses)
GENERIC = {"person", "persons", "government", "board", "institute", "authority", "owner", "land", "ship", "ordinance",
           "act", "rules", "regulations", "section", "member", "members", "year", "month", "day", "court", "officer",
           "company", "property", "vehicle", "building", "goods", "document", "public", "state", "province"}


def _has(term: str, text: str) -> bool:
    """the term, or for one long word its inflected form ("imprisonment" ~ "imprisoned", "conviction" ~ "convicted")"""
    t = term.lower()
    pat = re.escape(t) + r"(?:s|es)?"
    if " " not in t and len(t) >= 8 and t.isalpha():
        pat = re.escape(t[: len(t) - 4]) + r"\w*"
    return re.search(r"(?<![\w-])" + pat + r"(?![\w-])", text.lower()) is not None


def terms_of(packet) -> tuple[str, ...]:
    """the legal vocabulary this packet brings: its definitions' terms, then the lexicon"""
    own = {t.lower() for i in packet.items if i.kind == "provision" and i.role == "definition"
           for t in defined_terms(i.text) if 2 < len(t) <= 60 and not t.isdigit() and t.lower() not in GENERIC}
    return tuple(sorted(own, key=lambda t: (-len(t.split()), t))) + LEXICON_TERMS


def retention(draft, packet) -> tuple[int, int]:
    """(kept, seen) over the draft's claims: a legal term seen in a claim's quoted words, and kept in its text.
    A longer term found first hides its parts ("public servant" is not also counted as "servant")."""
    vocab = terms_of(packet)
    kept = seen = 0
    for b in draft.blocks:
        for c in b.claims:
            quoted = " ".join(s.quote for s in c.support if s.quote).lower()
            if not quoted:
                continue
            found: list[str] = []
            for t in vocab:
                if _has(t, quoted) and not any(t in f for f in found):
                    found.append(t)
            seen += len(found)
            kept += sum(_has(t, c.text) for t in found)
    return kept, seen
