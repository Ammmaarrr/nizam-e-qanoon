"""D-185: the printed word chooses between a law's own section and its schedule's article that share a label.

'Article 5 of the Limitation Act' is the First Schedule's Article 5; 'section 5' is the Act's s.5. A constitution's
Articles are stored as sections, so where no article unit exists nothing is chosen away. Pure tests over a stand-in
session."""
from __future__ import annotations

from nizam.storage import citations as C
from nizam.storage.unit_search import Unit


class Session:
    def __init__(self, paths):
        self.paths = paths

    def law_alias(self, key):
        return None

    def instruments_titled(self, words, n, juris):
        return [("lim", "Limitation Act, 1908", 0)]

    def label_units(self, label, ids):
        return [Unit(f"u:{p}", p, ids[0]) for p in self.paths.get(label, [])]

    def child_by_label(self, unit, subs):
        return unit


LIMITATION = Session({"5": ["fed.act.y1908.pt_II.s_5", "fed.act.y1908.sch_FIRST_SCHEDULE.div_FIRST_DIVISION.pt_IV.art_5"],
                      "181": ["fed.act.y1908.sch_FIRST_SCHEDULE.div_THIRD_DIVISION.art_181"]})


def test_the_printed_word_chooses_the_unit():
    art = C.resolve(LIMITATION, C.Citation("Article 5 of the Limitation Act", "5", [], "Limitation Act"))
    assert art.resolved_unit.path.endswith(".art_5")
    sec = C.resolve(LIMITATION, C.Citation("section 5 of the Limitation Act", "5", [], "Limitation Act"))
    assert sec.resolved_unit.path.endswith(".s_5")
    for raw in ("Art. 5 Limitation Act", "S. 5 of the Limitation Act", "s.5 Limitation Act"):
        got = C.resolve(LIMITATION, C.Citation(raw, "5", [], "Limitation Act")).resolved_unit.path
        assert got.endswith(".art_5" if raw.startswith("Art") else ".s_5"), raw


def test_a_label_held_once_is_found_whatever_the_word():
    for raw in ("Article 181 of the Limitation Act", "section 181 of the Limitation Act"):
        assert C.resolve(LIMITATION, C.Citation(raw, "181", [], "Limitation Act")).resolved_unit.path.endswith(".art_181")


def test_no_article_unit_means_nothing_is_chosen_away():
    s = Session({"184": ["fed.constitution.y1973.pt_VII.ch_1.s_184"]})
    r = C.resolve(s, C.Citation("Article 184 of the Limitation Act", "184", [], "Limitation Act"))
    assert r.resolved_unit.path.endswith(".s_184")


def test_unit_word():
    assert C._unit_word("Article 5") == "art" and C._unit_word("Arts. 5 and 6") == "art"
    assert C._unit_word("section 5") == "s" and C._unit_word("Ss. 4-5") == "s" and C._unit_word("S.5") == "s"
    assert C._unit_word("302 PPC") is None
