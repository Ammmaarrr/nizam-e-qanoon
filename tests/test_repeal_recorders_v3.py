"""The repeal recorders' /3 readings (D-422, 27 Dec 2026), each pinned on the clause that taught it.

`record_statutory_repeals` /3 and `record_territorial_repeals` /3 read a clause's title past its lead-in, titles with
brackets, lists whose enactments are child clauses, 'the provisions of X relating/applicable to <province>', and they
refuse repeals that are deferred, that belong to a repealer whose commencement is an open question, or that are
printed in a law that is not the repealer. Every test is pure: no database."""
from __future__ import annotations

import pytest

from tools.record_statutory_repeals import (commencement_open, list_item_clauses, norm, not_the_repealer, plan,
                                            repeal_clauses, title_readings)
from tools.record_territorial_repeals import clause_territory, plan as terr_plan


def _whole(text: str) -> list[tuple[str, int]]:
    return [(norm(c["title"]), c["year"]) for c in repeal_clauses(text) if not c["qualified"]]


def _rows(inst, provisions, **kw):
    rows, stats = plan(inst, provisions, [], **kw)
    return [(r["repealed_instrument_id"], r["repealing_instrument_id"]) for r in rows], stats


# --- titles ----------------------------------------------------------------------------------------------------------

def test_a_title_may_hold_a_bracket_but_never_a_label_or_a_citation():
    titles = [c["title"] for c in repeal_clauses("The Excise Duty on Minerals (Labour Welfare) Act, 1967 is hereby "
                                                 "repealed.")]
    assert titles == ["The Excise Duty on Minerals (Labour Welfare) Act"]
    # a label bracket before the title is not part of it
    assert _whole("(1) The Dourine Act, 1910 is hereby repealed.") == [(norm("Dourine Act"), 1910)]
    # a bracket holding a year is a citation, never the title's own words
    titles = [c["title"] for c in repeal_clauses("The Trusts (Act II of 1882) Act, 1950 is hereby repealed.")]
    assert all("1882" not in t for t in titles)


def test_a_list_reads_its_first_enactment_and_a_comma_and_joiner():
    got = _whole("(1) The Dourine Act, 1910 (Act No. V of 1910), and the Glanders and Farcy Act, 1899 (Act No. "
                 "XIII of 1899), are hereby repealed.")
    assert sorted(got) == sorted([(norm("Dourine Act"), 1910), (norm("Glanders and Farcy Act"), 1899)])


def test_a_lead_qualifier_binds_every_item_of_a_list():
    # KP Sikh Religious Endowment Act, 1944 s.52: neither Act leaves Khyber Pakhtunkhwa's law
    text = ("So far as the religious endowments included in this Act are concerned the Religious Endowment Act, "
            "1863, and the Charitable and Religious Trust Act, 1920, are hereby repealed.")
    listed = [c for c in repeal_clauses(text) if c.get("listed")]
    assert {norm(c["title"]) for c in listed} >= {norm("Charitable and Religious Trust Act")}
    assert all(c["qualified"] for c in listed)
    inst = [("K", "kp", "act", "Sikh Gurdwaras Act, 1944", 1944, 1, 0),
            ("E", "kp", "act", "Religious Endowment Act, 1863", 1863, 2, 0),
            ("H", "kp", "act", "Charitable and Religious Trust Act, 1920", 1920, 3, 0)]
    assert _rows(inst, [("K", "s_52", 10, text)])[0] == []
    rows, _ = terr_plan([(*i, None) for i in inst], [("K", "s_52", 10, text)], [], frozenset(), {})
    assert rows == []


# --- lead-ins --------------------------------------------------------------------------------------------------------

def test_title_readings_name_what_the_dropped_words_are():
    assert title_readings("On the coming into force of this Act, the Coal Mines Labour Welfare Fund Act")[-1] == (
        "Coal Mines Labour Welfare Fund Act", "lead-in")
    assert title_readings("Subject as hereafter provided in this section the Pakistan General Sales Tax Act")[-1] == (
        "Pakistan General Sales Tax Act", "lead-in")
    assert title_readings("The provisions of the Child Marriage Restraint Act")[-1] == (
        "Child Marriage Restraint Act", "provisions of")
    assert title_readings("Clause (5) of section 2 and sections 43, 44 and 54 of the Patents and Designs Act")[-1][1] \
        == "part"
    assert title_readings("Section 9 of the Sindh Judicial Academy Act")[-1][1] == "part"


INST = [  # (id, jurisdiction, kind, title, year, observation, ordinal)
    ("R", "fed", "act", "Excise Duty on Minerals (Labour Welfare) Act, 1967", 1967, 1, 0),
    ("T", "fed", "act", "Coal Mines Labour Welfare Fund Act, 1947", 1947, 2, 0),
    ("S", "fed", "act", "Sales Tax Act, 1951", 1951, 3, 0),
    ("G", "fed", "act", "Pakistan General Sales Tax Act, 1948", 1948, 4, 0),
    ("D", "fed", "ordinance", "Registered Designs Ordinance, 2000", 2000, 5, 0),
    ("P", "fed", "act", "Patents and Designs Act, 1911", 1911, 6, 0),
    ("C", "fed", "act", "Child Marriage Restraint Act, 1929", 1929, 7, 0),
    ("X", "fed", "act", "Sindh Child Marriages Restraint Act, 2013", 2013, 8, 0),
]


def test_a_title_read_past_its_lead_in_is_a_whole_repeal():
    got, stats = _rows(INST, [
        ("R", "s_12.ss_1", 10, "On the coming into force of this Act, the Coal Mines Labour Welfare Fund Act, 1947 "
                               "shall stand repealed."),
        ("S", "s_40.ss_1", 11, "Subject as hereafter provided in this section the Pakistan General Sales Tax Act, "
                               "1948, is repealed.")])
    assert sorted(got) == [("G", "S"), ("T", "R")]
    assert stats["title read after its lead-in"] == 2


def test_parts_of_an_act_named_further_back_never_repeal_the_whole():
    # Registered Designs Ordinance, 2000 s.36: the /2 recorder repealed the whole Patents and Designs Act, 1911
    got, _ = _rows(INST, [("D", "ch_IX.s_36", 12, "Clause (5) of section 2 and sections 43, 44, 45, 46, 47, 48, 49, "
                                                  "50, 51, 52, 53, and 54 of the Patents and Designs Act, 1911, (II of "
                                                  "1911) are hereby repealed.")],
                   continued={"D": "ordinance_continued_by_art270AA_1999_2003"})
    assert got == []


def test_the_provisions_of_an_act_are_not_its_whole_repeal_without_a_territory():
    got, _ = _rows(INST, [("X", "s_13.ss_1", 13, "The provisions of the Child Marriage Restraint Act, 1929 are "
                                                 "hereby repealed.")])
    assert got == []


# --- what the words between the title and the verb add ---------------------------------------------------------------

def test_rules_made_under_it_are_added_not_a_narrowing():
    assert _whole("The Balochistan Wildlife Protection Act, 1974 (Act No. XIX of 1974) and the rules made there "
                  "under is hereby repealed.") == [(norm("Balochistan Wildlife Protection Act"), 1974)]
    assert _whole("The Azad Jammu and Kashmir Government Act, 1964, together with the Act amending it and the rules "
                  "made thereunder, is hereby repealed.") == [(norm("Azad Jammu and Kashmir Government Act"), 1964)]


def test_notifications_under_an_act_are_not_the_act():
    # KP Mines and Minerals Act, 2017 s.66: the Finance Act stays law
    cs = repeal_clauses("On commencement of the Khyber Pakhtunkhwa Finance Act, 2024, all notifications with regard "
                        "to the rates of royalties shall stand repealed.")
    assert all(c["qualified"] for c in cs)
    # Punjab Water Act, 2019 schedule: '28 To stand repealed' names a section
    cs = repeal_clauses("The Punjab Water Act, 1975 (XXX of 1975) 28 To stand repealed.")
    assert all(c["qualified"] for c in cs)


# --- list items in child clauses -------------------------------------------------------------------------------------

HEAD = "The following enactments are hereby repealed:--"


@pytest.mark.parametrize("item,title,year", [
    ("(a) the Vaccination Act, 1880 (XIII of 1880);", "Vaccination Act", 1880),
    ("(a) the Co-operative Societies Act, 1912 3; and", "Co-operative Societies Act", 1912),   # a footnote numeral
])
def test_a_child_item_of_a_repeal_list_is_a_clause(item, title, year):
    [c] = list_item_clauses(HEAD, item)
    assert (c["title"], c["year"], c["qualified"]) == (title, year, False)


def test_a_child_item_with_more_words_is_qualified_and_a_head_without_repeal_reads_nothing():
    [c] = list_item_clauses(HEAD, "(b) the Bombay Vaccination Act, 1877, as applicable to the district of Karachi;")
    assert c["qualified"]
    assert list_item_clauses("The following enactments are hereby amended:--", "(a) the Vaccination Act, 1880;") == []


def test_plan_reads_a_list_item_row():
    inst = [("W", "fed", "act", "Vaccination Ordinance, 1958", 1958, 1, 0),   # held as an Act here for the test
            ("V", "fed", "act", "Vaccination Act, 1880", 1880, 2, 0)]
    got, _ = _rows(inst, [("W", "s_16.cl_a", 10, "(a) the Vaccination Act, 1880 (XIII of 1880);", HEAD)])
    assert got == [("V", "W")]


# --- repeals that are not (yet) in effect, or not the repealer's -----------------------------------------------------

def test_a_deferred_repeal_waits_for_its_notification():
    inst = [("N", "fed", "act", "National Agri-trade and Food Safety Authority Act, 2026", 2026, 1, 0),
            ("O", "fed", "act", "Pakistan Animal Quarantine Act, 1979", 1979, 2, 0)]
    got, stats = _rows(inst, [("N", "s_34.ss_1", 10, "The Pakistan Animal Quarantine Act, 1979 shall stand repealed "
                                                     "on such date as the Federal Government may by notification in "
                                                     "the official Gazette appoint.")])
    assert got == [] and stats["skipped: the clause puts the repeal off to a notified date"] == 1


def test_only_a_named_open_commencement_stops_a_repealer():
    rows = [("L", "Punjab Labour Code, 2026"), ("I", "Income Tax Ordinance, 2001"), ("B", "Boilers Act, 2026")]
    assert commencement_open(rows) == frozenset({"L"})
    inst = [("L", "punjab", "act", "Punjab Labour Code, 2026", 2026, 1, 0),
            ("F", "punjab", "act", "Punjab Factories Act, 1934", 1934, 2, 0)]
    prov = [("L", "s_435", 10, "The Punjab Factories Act, 1934 is hereby repealed.")]
    assert _rows(inst, prov)[0] == [("F", "L")]
    got, stats = _rows(inst, prov, uncommenced=frozenset({"L"}))
    assert got == [] and stats["skipped: the repealer's commencement is an open question"] == 1


@pytest.mark.parametrize("title,path,refused", [
    ("Estacode Edition 2016", "ch_1.s_4", True),                 # a compilation reprinting the service laws
    ("Emigration Act, 1976", "s_45", True),                      # the Drugs Act, 1976 text inside that document
    ("Emigration Act, 1976", "s_45.ss_1", True),
    ("Emigration Act, 1976", "s_10", False),
    ("Emigration Act, 1922", "s_45", False),
    ("Contempt of Court Act, 2012", "s_20", True),               # its standing is to be verified
    ("Contempt of Court Act, 1976", "s_20", False),
])
def test_a_provision_that_is_not_the_repealers_own_enactment(title, path, refused):
    assert bool(not_the_repealer(title, path)) is refused


# --- territorial: 'the provisions of X relating/applicable to <province>' --------------------------------------------

@pytest.mark.parametrize("qual", [", relating to the Province of Sindh", " applicable to the Province of Sindh"])
def test_relating_or_applicable_to_the_own_province_confines_the_repeal(qual):
    assert clause_territory(qual, "", "sindh") == ("sindh", "the clause confines the repeal to the repealer's territory")


def test_relating_to_a_subject_is_not_a_territory_so_the_provisions_of_an_act_stay_law():
    # 'relating to' reads as a place only when a place follows; the provisions of an Act on a subject are a part
    assert clause_territory(" relating to the registration of societies", "", "sindh")[1] == \
        "a provincial Act repeals for its own province"
    inst = [("X", "sindh", "act", "Sindh Societies Act, 2020", 2020, 1, 0, None),
            ("C", "fed", "act", "Societies Registration Act, 1860", 1860, 2, 0, None)]
    prov = [("X", "s_40", 10, "The provisions of the Societies Registration Act, 1860, relating to the registration "
                              "of societies are hereby repealed.")]
    rows, _ = terr_plan(inst, prov, [], frozenset(), {"C": ["sindh"]})
    assert rows == []


def test_territorial_plan_takes_the_provisions_of_an_act_for_the_province_named():
    inst = [("X", "sindh", "act", "Sindh Child Marriages Restraint Act, 2013", 2013, 1, 0, None),
            ("C", "fed", "act", "Child Marriage Restraint Act, 1929", 1929, 2, 0, None)]
    reach = {"C": ["fed", "punjab", "sindh", "kp", "balochistan", "ict"]}
    named = [("X", "s_13.ss_1", 10, "The provisions of the Child Marriage Restraint Act, 1929, relating to the "
                                    "Province of Sindh are hereby repealed.")]
    rows, _ = terr_plan(inst, named, [], frozenset(), reach)
    assert [(r["repealed_instrument_id"], r["territory"]) for r in rows] == [("C", "sindh")]
    bare = [("X", "s_13.ss_1", 10, "The provisions of the Child Marriage Restraint Act, 1929 are hereby repealed.")]
    rows, stats = terr_plan(inst, bare, [], frozenset(), reach)
    assert rows == [] and stats["skipped: 'the provisions of' with no territory named"] == 1
