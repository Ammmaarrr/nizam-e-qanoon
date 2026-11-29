"""D-185: the printed word chooses between a law's own section and its schedule's article that share a label.

'Article 5 of the Limitation Act' is the First Schedule's Article 5; 'section 5' is the Act's s.5. A constitution's
Articles are stored as sections, so where no article unit exists nothing is chosen away. Pure tests over a stand-in
session."""
from __future__ import annotations

from nizam.storage import citations as C
from nizam.storage.unit_search import Unit


class Session:
    def __init__(self, paths, ceilings=None):
        self.paths = paths
        # the Act numbers ss.1-32 and its Schedule's Articles 1-183 (a constitution: sections only)
        self.ceilings = {"section": 32, "article": 183} if ceilings is None else ceilings

    def kind_ceiling(self, instrument_id, kind):
        return self.ceilings.get(kind, 0)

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
    s = Session({"184": ["fed.constitution.y1973.pt_VII.ch_1.s_184"]}, ceilings={"section": 280})
    r = C.resolve(s, C.Citation("Article 184 of the Limitation Act", "184", [], "Limitation Act"))
    assert r.resolved_unit.path.endswith(".s_184")


def test_unit_word():
    assert C._unit_word("Article 5") == "art" and C._unit_word("Arts. 5 and 6") == "art"
    assert C._unit_word("section 5") == "s" and C._unit_word("Ss. 4-5") == "s" and C._unit_word("S.5") == "s"
    assert C._unit_word("302 PPC") is None


def test_a_unit_inside_the_printed_kinds_numbering_is_not_moved_to_the_other_kind():
    # D-186: the Act numbers ss.1-32 and holds no s.30; 'section 30' names a section the law does not hold, never
    # Article 30. 'Articles 4' (the Schedule holds no Article 4) is not s.4. 'section 120' lies beyond s.32: the
    # courts' loose usage for Article 120, which stands.
    s = Session({"30": ["fed.act.y1908.sch_FIRST_SCHEDULE.div_FIRST_DIVISION.pt_IV.art_30"],
                 "4": ["fed.act.y1908.pt_II.s_4"],
                 "120": ["fed.act.y1908.sch_FIRST_SCHEDULE.div_FIRST_DIVISION.pt_VI.art_120"]})
    r = C.resolve(s, C.Citation("section 30 of the Limitation Act", "30", [], "Limitation Act"))
    assert r.resolved_unit is None and "no unit labelled" in r.unresolved
    assert C.resolve(s, C.Citation("Articles 4 Limitation Act", "4", [], "Limitation Act")).resolved_unit is None
    assert C.resolve(s, C.Citation("Article 30 of the Limitation Act", "30", [],
                                   "Limitation Act")).resolved_unit.path.endswith(".art_30")
    assert C.resolve(s, C.Citation("section 120 of the Limitation Act", "120", [],
                                   "Limitation Act")).resolved_unit.path.endswith(".art_120")
    # no printed word: the one unit stands
    assert C.resolve(s, C.Citation("30 Limitation Act", "30", [], "Limitation Act")).resolved_unit is not None
