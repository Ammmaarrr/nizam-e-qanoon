"""D-447 (31 Dec 2026), read live: a daughter's share answered from a Part of the Succession Act that does not apply to a
Muslim's property, and "the officer shall pay for any damage" from a proviso about paying for a copy of the record."""
from __future__ import annotations

from dataclasses import replace

import pytest

from nizam.generation import reply as R
from nizam.retrieval import law_frame as LF

from test_generation_g0 import _packet  # noqa: E402
from test_generation_g2_t4 import _d, _verify  # noqa: E402

S29 = ("29. Application of Part\n  ___(1) This Part shall not apply to any intestacy occurring before the first day of January, 1866, "
       "or to the property of any Hindu, 1[Muslim], Buddhist, Sikh or Jaina.\n  (2) Save as provided in sub-section (1), "
       "this Part shall constitute the law of Pakistan in all cases of intestacy.")


@pytest.mark.parametrize("text,kind", [
    (S29, "part"),
    ("Nothing in this Chapter shall apply to Parsis.", "chapter"),
    ("The provisions of this Part shall apply only to direct insurance business.", "part"),
    ("Nothing in this Act shall apply to Parsis.", None),
    ("The provisions of this Part shall be in addition to any other law.", None),
])
def test_a_parts_own_reach_is_read_from_its_words(text, kind):
    assert [k for k, _t in LF.division_lines(text)] == ([kind] if kind else [])


def test_the_law_that_says_whose_law_decides_is_a_scope_line():
    (line,) = LF.scope_lines("Notwithstanding any custom or usage, in all questions regarding succession, dower and gifts "
                             "the rule of decision, subject to the provisions of any enactment for the time being in force, "
                             "shall be the Muslim Personal Law (Shariat) in case where the parties are Muslims.")
    assert "Muslim Personal Law" in line


def _with_part(governs=True):
    p = _packet()
    out, _r = _verify(_d(), p)
    h = next(h for b in out.blocks if b.kind in R.STATED for c in b.claims for h in c.citations)
    it = p.item(h)
    law = it.label.rsplit(",", 1)[0]
    s29 = replace(it, key="u-29", unit_id="u-29", label=f"{law}, s. 29", text=S29, role="reference", heading="Application of Part",
                  version_ids=("v-u-29",), node_ids=("u-29",))
    p2 = replace(p, items=p.items + (s29,), coverage={**(p.coverage or {}), "frame": {
        "applies": ["u-29"], "procedure": [], "on_subject": [],
        "division": {"u-29": [it.unit_id if governs else "another"]}}})

    class Live:
        def live_versions(self, packet, ids):
            return set(ids)
    return R.with_frame(out, p2, Live()), p2, h


def test_a_rules_part_is_shown_beside_the_rule_and_only_a_rule_of_that_part():
    a, p, h = _with_part()
    (got,) = R.reach_of(a, p)
    assert got[1].startswith("This Part shall not apply") and "Muslim" in got[1] and "1[" not in got[1] and h in got[2]
    a, p, _h = _with_part(governs=False)
    assert R.reach_of(a, p) == ()


def test_the_line_follows_the_first_sentence_that_rests_on_the_rule():
    a, p, h = _with_part()
    rep = R.composed(a, p, R.frame_of(a, p))
    xs = rep.short + tuple(x for _h, ls in rep.sections for x in ls)
    at = next(k for k, x in enumerate(xs) if h in x.citations)
    assert xs[at + 1].text.startswith("The law says what this rule covers: “This Part shall not apply")
    assert sum("This Part shall not apply" in x.text for x in (*xs, *rep.applies, *rep.limits)) == 1


def test_a_reply_that_already_says_it_is_left_as_written():
    a, p, h = _with_part()
    s29 = next(x for x, it in zip(p.handles, p.items) if it.key == "u-29")
    base = R.composed(a, p, ())
    said = (R.Line("Children share equally.", ("C1",), (h,), "reply"),
            R.Line("This does not cover the property of a Muslim.", ("L1",), (s29,), "reply"))
    assert R._with_reach(replace(base, short=said, sections=()), a, p).short == said


def test_a_proviso_that_points_back_carries_the_line_it_points_to():
    nodes = ["(5) The owner shall on application be furnished with a copy of the record by the Magistrate:",
             "Provided that he shall pay for the same unless the Magistrate thinks fit to furnish it free of cost.]"]
    assert R._limit_text(nodes, 1).startswith("(5) The owner shall on application be furnished with a copy")
    assert R._limit_text(nodes[1:], 0) is None
    son = ["Provided that the widow of a predeceased son shall inherit in like manner as a son:",
           "Provided further that the same provision shall apply to the widow of a predeceased son of a predeceased son."]
    assert R._limit_text(son, 1).startswith("Provided that the widow of a predeceased son shall inherit")
    whole = "Provided that no such officer shall search for anything in the custody of a bank."
    assert R._limit_text([nodes[0], whole], 1) == whole


@pytest.mark.parametrize("text,said,bad", [
    ("The officer shall pay for any damage caused by breaking open.", "he shall pay for the same unless the magistrate", "damage"),
    ("The tenant may be evicted; eviction needs an order.", "the tenant shall be ejected", None),
    ("The court can order compensation.", "the court may direct payment of damages", None),
    ("There is a penalty.", "shall be punishable with fine", None),
    ("There is a fee.", "on the prescribed form", "fee"),
])
def test_a_liability_nothing_cited_names_is_refused(text, said, bad):
    assert R._liability_added(text, said) == bad
