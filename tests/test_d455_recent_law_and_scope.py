"""D-455 (1 Jan 2027), read live: an unpaid-salary answer stood on a 2026 Code whose start waits on a notice nobody has shown, and
carried '130. Application of Chapter 3 If no specific exclusion is provided ...' in its short answer."""
from __future__ import annotations

from dataclasses import replace

import pytest

from nizam.generation import reply as R
from nizam.storage.evidence_read import starts_on_notice

from test_d447_scope_and_liability import _with_part  # noqa: E402


@pytest.mark.parametrize("text,waits", [
    ("It shall come into force on such date as the Government may, by notification in the official Gazette, specify.", True),
    ("It shall come into force on such date as may be notified by the Provincial Government in the official Gazette.", True),
    ("It shall come into force at once on such date as the Department may by notification in the official Gazette specify.", True),
    ("It shall come into force at once.", False),
    ("These regulations shall come into force on the date of their publication in the Official Gazette.", False),
    ("This Act shall come into force on the first day of July 2024 except the provisions of section 4 which shall come into "
     "force on such date as the Government may, by notification, specify.", False),
    ("These regulations shall come into force at once except the following regulations which shall come into force on such date "
     "as the Commission may, by notification, appoint.", False),
])
def test_a_start_left_to_a_notice_is_read_from_the_laws_words(text, waits):
    assert starts_on_notice(text) is waits


def _waiting(a, p, h):
    it = p.item(h)
    return replace(p, items=tuple(replace(x, facts=x.facts + (("starts_by", "notice"),)) if x is it else x for x in p.items))


def test_a_law_whose_start_is_not_recorded_is_said_to_be_so_once_at_the_end_of_the_short_answer():
    a, p, h = _with_part(governs=False)
    rep = R.composed(a, _waiting(a, p, h), ())
    told = [x for x in rep.short if "No such notice is held here" in x.text]
    assert len(told) == 1 and rep.short[-1] is told[0] and told[0].citations == (h,)
    assert not [x for x in R.composed(a, p, ()).short if "No such notice" in x.text]


def test_a_scope_that_leaves_nobody_out_is_not_put_beside_the_rule(monkeypatch):
    a, p, h = _with_part()
    plain = "130. Application of Part\n  (1) This Part shall apply to employers and employees."
    p = replace(p, items=tuple(replace(x, text=plain) if x.key == "u-29" else x for x in p.items))
    rep = R.composed(a, p, R.frame_of(a, p))
    assert not [x for x in rep.short if x.text.startswith("The law says what this rule covers")]
    assert "This Part shall apply to employers" in " ".join(x.text for x in rep.applies) and "130." not in " ".join(x.text for x in rep.applies)


def test_a_relative_is_not_given_the_other_sex():
    assert R._own_sex("If your brother is female") == "If the person is female"
    assert R._own_sex("If your sister is female") == "If your sister is female"


def test_a_line_that_ends_where_its_list_should_start_is_no_limit():
    """'Provided that such policing plan shall include-' was stored with an invisible hyphen, so it read as a whole line"""
    assert R._OPEN_END.search("Provided that such policing plan shall include-")


def test_a_question_back_asks_a_fact_never_the_law():
    from nizam.generation.reply import _asks_law
    assert _asks_law("Does the theft you are reporting involve a cognizable offence?")
    assert _asks_law("Is the offence bailable or non-bailable?")
    assert not _asks_law("How much was stolen, and when?")
    assert not _asks_law("Was the cheque given to repay a loan?")


def test_a_proviso_that_points_to_its_own_clause_stands_without_the_line_before():
    from nizam.generation.reply import _limit_text
    nodes = ["(iv) non-registration of First Information Report.",
             "Provided that where the complaint does not fall within its competence, the Commission shall forward the same "
             "to the appropriate authority."]
    assert _limit_text(nodes, 1).startswith("Provided that where the complaint")
    back = ["The accused may have a copy of the record.", "Provided that he shall pay for the same."]
    assert _limit_text(back, 1).startswith("The accused may have a copy")
