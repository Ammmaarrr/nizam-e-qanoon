"""What people type to find a law: its short name, a section, an Order and Rule (D-455)."""
from datetime import date

import pytest

from nizam.retrieval.aliases import gloss, term_words
from nizam.storage.law_names import order_and_rule, words


@pytest.mark.parametrize("typed, read", [
    ("Order VII Rule 11 CPC", ("ORDER VII", "11", [])), ("O. 7 R. 11(d) CPC", ("ORDER VII", "11", ["d"])),
    ("order 39 rule 2-A", ("ORDER XXXIX", "2A", [])), ("Order VI, Rule 17 of the Code of Civil Procedure, 1908", ("ORDER VI", "17", [])),
    ("Order XXXIII Rule 5 of the Supreme Court Rules, 1980", None), ("section 302 PPC", None), ("in order to rule 5 people", None)])
def test_an_order_and_rule_is_read_as_lawyers_write_it(typed, read):
    assert order_and_rule(typed) == read


def test_a_name_is_its_words_and_an_urdu_term_has_the_statutes_word():
    assert words("The Qanun-e-Shahadat (Order), 1984") == ["qanun", "e", "shahadat", "order", "1984"]
    assert term_words("haq mehr") == ["dower"] and gloss("haq mehr") == []     # retrieval's own gloss is unchanged
    assert term_words("specific relief") == []


@pytest.fixture(scope="module")
def library():
    from nizam.storage.library_read import LibraryRead
    try:
        repo = LibraryRead()
        repo.open()
        repo.pool.wait(5)
    except Exception:                                           # noqa: BLE001
        pytest.skip("no database")
    yield repo
    repo.close()


DAY = date(2027, 1, 1)


@pytest.mark.parametrize("typed, title", [
    ("crpc", "Code of Criminal Procedure"), ("Cr.P.C", "Code of Criminal Procedure"), ("ppc 302", "Pakistan Penal Code"),
    ("qanun e shahadat", "Qanun-e-Shahadat"), ("tenancy punjab", "Punjab Tenancy Act"), ("mflo", "Muslim Family Laws Ordinance"),
    ("penal code", "Pakistan Penal Code"), ("dissolution of muslim marriages", "Dissolution of Muslim Marriages Act")])
def test_the_law_a_reader_means_comes_first(library, typed, title):
    rows = library.instruments(q=typed, jurisdiction="", kind="", after=None, limit=3, as_of=DAY)
    assert rows and title.lower() in rows[0]["title"].lower()


def test_every_law_is_still_listed_and_a_page_continues(library):
    first = library.instruments(q="tax", jurisdiction="", kind="", after=None, limit=5, as_of=DAY)
    last = first[-1]
    after = [last["sort_rank"], int(last["reliance"]), last["sort_title"], str(last["id"])]
    second = library.instruments(q="tax", jurisdiction="", kind="", after=after, limit=5, as_of=DAY)
    assert len(first) == len(second) == 5 and not {r["id"] for r in first} & {r["id"] for r in second}
    assert len(library.instruments(q="", jurisdiction="", kind="", after=None, limit=5, as_of=DAY)) == 5
    assert library.instruments(q="%", jurisdiction="", kind="", after=None, limit=5, as_of=DAY) == []


@pytest.mark.parametrize("typed, label", [("ppc 302", "302"), ("Order VII Rule 11 CPC", "ORDER VII, 11"), ("o. 39 r 1", "ORDER XXXIX, 1")])
def test_a_typed_unit_is_the_recorded_one(library, typed, label):
    assert library.unit_typed(q=typed, jurisdiction="", as_of=DAY)["units"][0]["label"] == label


def test_no_unit_is_made_up(library):
    for typed in ("Order VII Rule 99 CPC", "ppc 9999", "article 199", "bail"):
        assert library.unit_typed(q=typed, jurisdiction="", as_of=DAY) is None
    assert library.unit_typed(q="ppc 302", jurisdiction="sindh", as_of=DAY) is None


# ---------------------------------------------------------------- a case by its citation, with no model

@pytest.fixture(scope="module")
def judgments():
    from nizam.storage.judgment_read import JudgmentRead
    try:
        repo = JudgmentRead()
        repo.open()
        with repo.transaction() as conn:
            conn.execute("SELECT 1")
    except Exception:                                           # noqa: BLE001
        pytest.skip("no database")
    yield repo
    repo.close()


class NoModel:
    def __getattr__(self, name):
        raise AssertionError("a citation is looked up, never searched for")


@pytest.mark.parametrize("typed", ["PLD 2021 SC 600", "the Supreme Court judgment reported as PLD 2016 SC 1",
                                   "Civil Appeal No. 415 of 2018"])
def test_a_citation_finds_its_case_from_records(judgments, typed):
    from nizam.retrieval import precedent as P
    found = P.search(typed, as_of=DAY, repo=judgments, named_only=True, encoder=NoModel(), paragraph_reranker=NoModel())
    assert found.mode == "named_case" and found.hits and {"case"} == {g for h in found.hits for g in h.generators}


@pytest.mark.parametrize("typed", ["bail", "PLD 2021 SC 600 on bail", "PLD 2099 SC 1"])
def test_anything_else_is_left_to_the_search(judgments, typed):
    from nizam.retrieval import precedent as P
    assert P.search(typed, as_of=DAY, repo=judgments, named_only=True, encoder=NoModel()) is None


def test_a_judgment_decided_later_is_not_shown(judgments):
    from nizam.retrieval import precedent as P
    early = P.search("PLD 2016 SC 1", as_of=date(2010, 1, 1), repo=judgments, named_only=True)
    assert early is None or early.hits == []


# ---------------------------------------------------------------- one citation form

def test_an_orders_numbered_units_are_its_rules():
    from nizam.storage.unit_citation import citation
    cpc = "Code of Civil Procedure, 1908"
    assert citation("order", "ORDER VII", cpc, [("clause", "11"), ("clause", "d")]) == f"{cpc}, Order VII, Rule 11(d)"
    assert citation("order", "ORDER VII", cpc) == f"{cpc}, Order VII"
    assert citation("section", "12", cpc, [("subsection", "2")]) == f"{cpc}, s. 12(2)"
    assert citation("schedule", "THE FIRST SCHEDULE", "X Act", [("clause", "3")], 1990) == "X Act, 1990, The First Schedule(3)"


def test_no_unit_is_cited_without_its_section(judgments):
    from nizam.storage.unit_citation import unit_citations
    with judgments.transaction() as conn:
        ids = [str(r["id"]) for r in conn.execute(
            """SELECT p.id FROM provision p JOIN instrument i ON i.id = p.instrument_id AND i.is_active
                WHERE p.is_active AND p.kind::text IN ('subsection', 'clause') AND i.short_title ~ '^Code of C.*Under Review' LIMIT 400""")]
        cites = unit_citations(conn, ids)
    assert len(cites) == len(ids)
    import re
    assert not [c for c in cites.values() if re.search(r", (?:subsection|clause) |Under Review| ,", c or "")]


def test_an_order_and_rule_in_a_question_is_read_as_a_citation():
    # D-455: "Order VI Rule 17 CPC", named outright, found no provision
    from nizam.storage.law_names import rule_citations
    got = rule_citations("Can a plaint be amended under Order VI Rule 17 CPC after limitation has expired?")
    assert len(got) == 1 and got[0].order
    assert rule_citations("The court may order rule 5 to be read out") == []
