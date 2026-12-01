"""D-235: the hard question families (tools/finetune/hard_export.py) and the import's check that a packet holds what
makes the question hard (rewrite_import.needs_missing). Pure functions; the database queries run in the dry run."""
from __future__ import annotations

from types import SimpleNamespace as NS

from tools.finetune.difficulty import features, tier, WEIGHTS
from tools.finetune.hard_export import BRIEFS, brief, conditions, take
from tools.finetune.rewrite_import import TWINNED, needs_missing


def test_a_missing_fact_section_needs_two_personal_facts_read_outside_law_names():
    assert conditions("If the wife is a minor, the guardian may apply") >= {"wife", "minor", "guardian"}
    # "the Christian Marriage Act, 1872" names a law, not a fact about anyone: one fact is left, too few
    assert conditions("copies sent under the Christian Marriage Act, 1872 or the Parsi Marriage and Divorce Act") == set()
    assert len(conditions("indexes of registers sent by the Registrar under the Christian Marriage Act")) < 2


def _seed(fam, law, place="punjab", path="1.2", heading="Eviction of tenant", n=1):
    return dict(family=fam, law=law, need_units=[f"u{n}"], paths=[path], laws=[law], headings=[heading])


def test_take_keeps_one_seed_a_law_and_drops_held_out_gold_and_unaskable_ones():
    laws = {"a": ("Punjab Rented Premises Act", "punjab"), "b": ("Sindh Rented Premises Ordinance", "sindh"),
            "g": ("Gilgit-Baltistan Act", "gb")}
    stream = [_seed("H2", "a"), _seed("H2", "a", n=2),                    # a second seed of law a: capped
              _seed("H2", "x"),                                             # x is not served (or held out): dropped
              _seed("H2", "b", path="9.9"),                                 # inside a gold unit: dropped
              _seed("H2", "b", heading="Short title and commencement"),     # not a question anyone asks: dropped
              _seed("H2", "g"), _seed("H2", "g", n=2), _seed("H2", "g", n=3)]   # a small place: two a law
    got = take(stream, laws, {"9.9"}, 10)
    assert [(s["law"], s["need_units"][0]) for s in got] == [("a", "u1"), ("g", "u1"), ("g", "u2")]
    assert got[0]["place"] == "punjab"
    # H3 allows more seeds a law: family law is few laws with many sections that turn on a fact
    assert len(take([_seed("H3", "a", n=i) for i in range(10)], laws, set(), 20)) == 8


def test_a_brief_names_the_place_and_both_provisions_and_never_their_numbers():
    laws = {"a": ("The Punjab Land Revenue Act, 1967", "punjab"), "b": ("The Registration Act, 1908", "fed")}
    s = dict(family="H1", law="a", laws=["a", "b"], paths=["p1", "p2"], headings=["Mutations", "Registration"],
             how="subject to", place="punjab")
    system, user = brief(s, {"p1": "A mutation shall be ...", "p2": "Every document shall be registered ..."}, laws)
    assert "subject to provision B" in system and "Never name a section" in system
    assert "Place: Punjab" in user and "Provision A (the Punjab Land Revenue Act;" in user and "Provision B" in user
    assert "1967" not in user and "1908" not in user                      # the law's name only, as LAWS gives it
    assert set(BRIEFS) == {"H1", "H2", "H3", "H4", "H6", "H7"}


def test_the_import_keeps_a_hard_question_only_if_its_packet_holds_every_needed_unit():
    packet = NS(items=[NS(unit_id="u1"), NS(unit_id="u2"), NS(unit_id=None)])
    assert needs_missing(dict(need_units=["u1", "u2"]), packet) == []
    assert needs_missing(dict(need_units=["u1", "u9"]), packet) == ["u9"]
    assert needs_missing(dict(law="x"), packet) == []                    # a coverage (rewrite1) seed has none
    assert TWINNED == {"H1", "H2", "H3", "H4"}


def test_a_hard_family_question_starts_in_the_hard_tier():
    row = dict(packet=dict(items=[dict(key="k", role="governing", text="The tenant shall pay rent.", unit_id="u")],
                           conflicts=[], question="My landlord ..."), question="My landlord ...")
    f = features(row, "scenario", "k", "H1")
    assert f["hard_family"] and tier(sum(WEIGHTS[k] for k, v in f.items() if v)) == "hard"
    f = features(row, "citizen", "k", None)
    assert not f["hard_family"] and not f["family"]


def test_law_words_questions_name_laws_as_people_do_and_skip_amending_sections():
    from tools.finetune.law_words_questions import AMENDING, AMENDING_LAW, asked_name
    assert asked_name("Baln Board of Intermediate & Secondary Edn Act, 1977") == \
        "the Balochistan Board of Intermediate & Secondary Education Act"
    assert AMENDING.search("Amendment in Act II of 1899") and not AMENDING.search("Leave to defend")
    assert AMENDING_LAW.search("The Punjab Finance Act, 2019") and not AMENDING_LAW.search("The Prisoners Act, 1900")


def test_the_gpu_import_replays_the_served_nf4_reranker_and_scopes_as_retrieval_does():
    """D-236: the replayed scores are keyed as the GPU host's 4-bit reranker, so the gate reads its `@nf4` calibration"""
    from tools.finetune.gpu_import import gpu_reranker_info, juris
    info = gpu_reranker_info()
    assert info.device == "gpu" and info.precision == "nf4" and info.model == "Qwen/Qwen3-Reranker-8B"
    assert juris("fed") == ("fed",) and juris("sindh") == ("sindh", "fed")
