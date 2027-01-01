"""D-445: what reading the live answers of 31 Dec 2026 line by line found, each kept from coming back."""
from __future__ import annotations

from dataclasses import replace

import pytest

from nizam.generation import reply as R
from nizam.generation import t1
from nizam.generation.packet import PacketItem
from nizam.shared import premises
from nizam.storage.unit_search import Session

from test_generation_g0 import _packet  # noqa: E402
from test_reply import _answer, _laws, _reply  # noqa: E402

HOME = "My landlord wants to evict me from a rented house because he needs it for his son. What must he show?"
OPENING = "The petitioner sought eviction of the respondent from shop No.1 in the Cantonment."
HOLDING = "The Act does not recognise the need of the children of the landlord as a valid ground for eviction."


def _rent(question=HOME, opening=OPENING):
    p = _packet(question=question)
    j = lambda key, text: PacketItem(kind="judgment_paragraph", role="interpretation", key=key, label="LHC/FAO/80/2018 para 7",  # noqa: E731
                                     text=text, judgment_id="shop", facts=(("court", "LHC"),), reads=("u161",))
    return replace(p, items=p.items + (j("s1", opening), j("s7", HOLDING)))


def _other(text, packet):
    return t1.other_premises(text, [i for i in packet.items if i.key == "s7"], packet)


def test_a_judgment_about_a_shop_is_no_answer_about_a_house_unless_it_says_so():
    assert _other("The need of the landlord's children is not a valid ground.", _rent())
    assert _other("In a case about a shop, the need of the landlord's children was no ground.", _rent()) is None


@pytest.mark.parametrize("packet", [
    _rent(question="My landlord wants to evict me from my shop for his son. What must he show?"),   # the same kind
    _rent(question="My landlord wants to evict me for his son. What must he show?"),                # no kind asked about
    _rent(question="Is theft from a house punished more heavily?"),                                 # not about letting
    _rent(opening="The petitioner sought eviction of the respondent from the rented premises."),    # no kind known
    _rent(opening="The Act gives a residential building and a commercial building different grounds."),
])
def test_nothing_is_said_where_the_kinds_do_not_differ_or_are_not_known(packet):
    assert _other("The need of the landlord's children is not a valid ground.", packet) is None


def test_a_non_residential_building_is_not_a_home():
    assert premises.kind("a non-residential building") == "trade"
    assert premises.kind("a residential building") == "home"


def test_a_sentence_cut_at_its_limit_is_not_shown_nor_is_what_goes_on_from_it():
    out, p = _answer()
    long = ("Anyone who accepts a gratification shall be punished " + "and " * 120)[:R.MAX_SENTENCE_CHARS]
    import json
    got = R._read(_reply(short=((long, ["C1"]), ("Government.", ["C1"]))), {c.claim_id for c in out.claims}
                  if hasattr(out, "claims") else {"C1", "C2", "C3"}, set())
    rep = R.judged(out, p, (), got)
    shown = [x.text for x in rep.short] + [x.text for _h, ls in rep.sections for x in ls]
    assert "Government." not in shown and not any(t.startswith(long[:60]) and t.endswith("and") for t in shown)
    assert sum((v[2] or "").startswith("REPLY_CUT") for v in rep.verdicts) == 2
    assert rep.short and json.dumps(shown)                   # the verified claim stands in its place


def test_life_is_not_dropped_from_a_punishment():
    says = lambda t: R._DEATH_OR_JAIL.search(t) is not None  # noqa: E731
    assert says("an act of terrorism punishable with death or imprisonment.")
    assert says("an offence punishable with death or imprisonment, or to a dangerous criminal")
    assert not says("punishable with death or imprisonment for life.")
    assert not says("punishable with death, imprisonment for life, or imprisonment for ten years")
    assert R._DEATH_OR_LIFE.search("an offence punishable with death or imprisonment for life")


def test_a_choice_cut_short_is_not_offered():
    out, p = _answer()
    facts = [str(f[0]) for f in R._facts(out, p)]
    if not facts:
        pytest.skip("the example answer asks nothing")
    q = dict(fact=facts[0], text="Who received the payment?", options=["A" * R.MAX_OPTION_CHARS, "A voter"])
    got = R._read(_reply(question=q), {"C1", "C2", "C3"}, set(facts))
    assert R.judged(out, p, (), got).question["options"] == []


class _Cur:
    def execute(self, *_a): ...
    def fetchall(self): return [("p498", "pre-arrest bail"), ("p498", "bail application"), ("p200", "private complaint")]


@pytest.mark.parametrize("question,found", [
    ("How do I get pre-arrest bail?", True),
    ("Can a person ask the court for bail before arrest, and from which court?", True),
    ("Can I get bail before being arrested?", True),
    ("Can my brother get bail before he is arrested?", True),
    ("Must the police tell me why before arrest, and can I get bail?", False),
    ("Can bail be granted after arrest?", False),
])
def test_bail_before_arrest_is_pre_arrest_bail(question, found):
    s = Session.__new__(Session)
    s.cur, s.juris = _Cur(), None
    s.units_of = lambda pids: {}
    assert ("pre-arrest bail" in s.named_units(question)[1]) is found


def test_the_writer_is_told_the_name_the_question_used():
    from nizam.generation.packet import asked_by_name
    from nizam.generation.prompt import model_facts
    assert asked_by_name({"parts": [{"candidates": {"court_names_units": {"u498": "pre-arrest bail"}}}, {"ms": 3}]}) == \
        {"u498": "pre-arrest bail"}
    assert asked_by_name(None) == {} and asked_by_name({"court_names_units": {"u": ""}}) == {}
    assert model_facts((("kind", "act"), ("courts_call_it", "pre-arrest bail"))) == "kind: act; courts_call_it: pre-arrest bail"
