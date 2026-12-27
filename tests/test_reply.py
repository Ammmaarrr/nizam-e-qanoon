"""D-423: the reply. The verified answer written for the person who asked; every sentence checked again by rules only;
the verified claims fill every gap; nothing verified is dropped; one call, no retry."""
from __future__ import annotations

import json
from dataclasses import replace

import pytest

from nizam.generation import reply as R
from nizam.generation import t1
from nizam.generation.contracts import ProviderCompletion, ProviderFailure
from nizam.generation.providers.fake import ScriptedProvider

from test_generation_g0 import _packet  # noqa: E402
from test_generation_g2_t4 import _d, _verify  # noqa: E402


def _answer():
    p = _packet()
    out, _r = _verify(_d(), p)
    return out, p


def _laws(p):
    return {t1._law_key(i.label or "") for i in p.items if i.kind == "provision" and i.label} - {""}


def _reply(short=(("Yes. Anyone who accepts a gratification shall be punished.", ["C1"]),), sections=(),
           next_steps=(), changes_if=(), question=None, answer_type="yes"):
    pt = lambda xs: [dict(text=t, claims=list(c)) for t, c in xs]  # noqa: E731
    return json.dumps(dict(answer_type=answer_type, short_answer=pt(short),
                           sections=[dict(heading=h, points=pt(ps)) for h, ps in sections],
                           next_steps=pt(next_steps), changes_if=pt(changes_if), question_back=question))


def _shown(rep):
    return ([x for x in rep.short] + [x for _h, ls in rep.sections for x in ls] + list(rep.next_steps)
            + list(rep.changes_if) + list(rep.limits))


# ------------------------------------------------------------------------------------------------ the sentence check

@pytest.mark.parametrize("text,ids,code", [
    ("Yes. Anyone who accepts a gratification shall be punished.", ("C1",), None),
    ("Anyone who accepts a gratification can be punished with a fine.", ("C2",), None),
    ("You should report the official to the police.", ("C1",), "REPLY_REGISTER"),
    ("Under section 161 a person who accepts a gratification shall be punished.", ("C1",), "REPLY_FORBIDDEN"),
    ("The evidence shows that bribery is punished.", ("C1",), "REPLY_SYSTEM_WORDS"),
    ("Anyone who accepts a gratification shall be punished with 7 years in jail.", ("C2",), "REPLY_T1_QUANTITY"),
    ("Anyone who accepts a gratification is always punished.", ("C1",), "REPLY_ABSOLUTE"),
    ("Anyone who accepts a gratification shall not be punished.", ("C1",), "REPLY_POLARITY"),
    ("Anyone who accepts a gratification can't be punished.", ("C1",), "REPLY_POLARITY"),
    ("No. Anyone who accepts a gratification shall be punished.", ("C1",), None),
    ("Under the Prevention of Corruption Act a person who accepts a gratification shall be punished.", ("C1",),
     "REPLY_LAWNAME"),
    ("Anyone who accepts a gratification shall be punished.", (), "REPLY_UNSUPPORTED"),
])
def test_every_sentence_is_checked_by_rules(text, ids, code):
    out, p = _answer()
    why = R.check_sentence(text, ids, R._claims_by_id(out), {}, out, p, _laws(p), "short")
    assert (why is None) if code is None else (why or "").startswith(code), why


def test_condition_words_are_read_through_contractions():
    assert R._keep_words("He shall not be evicted unless the Controller orders it within 15 days, except if he "
                         "can't pay") == {"if", "not", "except", "within"}


# ------------------------------------------------------------------------------------------------ compose

def test_a_good_reply_is_shown_as_written_and_recorded():
    out, p = _answer()
    prov = ScriptedProvider(_reply(sections=(("What the punishment is",
                                              (("Anyone who accepts a gratification can be punished with a fine.",
                                                ["C2"]),)),)))
    rep = R.compose(out, p, prov)
    assert not rep.composed and rep.failure is None and rep.answer_type == "yes"
    assert [x.by for x in _shown(rep)] == ["reply", "reply"]
    assert rep.short[0].citations == tuple(R._claims_by_id(out)["C1"].citations)      # handles from the claim (INV-1)
    assert all(v[1] == "pass" for v in rep.verdicts)
    req = prov.seen[0]
    assert req.schema_version == R.REPLY_SCHEMA_VERSION and req.temperature == 0.0
    ids = req.json_schema["properties"]["short_answer"]["items"]["properties"]["claims"]["items"]["enum"]
    assert set(ids) == {"C1", "C2"}                                  # only the answer's own claim ids can be cited
    rec = rep.record()
    assert rec["prompt_sha256"] == rep.prompt_sha256 and rec["completion"]["text"] == prov_text(rep)


def prov_text(rep):
    return rep.completion.text


def test_a_failed_sentence_is_replaced_by_its_claims_in_their_verified_words():
    out, p = _answer()
    rep = R.compose(out, p, ScriptedProvider(_reply(short=(("Anyone who accepts a gratification shall be punished "
                                                            "with 7 years in jail.", ["C1", "C2"]),))))
    assert [x.by for x in rep.short] == ["claim", "claim"]
    assert {x.claims[0] for x in rep.short} == {"C1", "C2"}
    assert all(x.reason.startswith("REPLY_T1_QUANTITY") for x in rep.short)


def test_a_claim_no_sentence_covers_is_never_dropped():
    out, p = _answer()
    rep = R.compose(out, p, ScriptedProvider(_reply()))                   # the reply leaves C2 out
    assert ("Also in the law", ) == tuple(h for h, _ls in rep.sections)
    (h, ls), = rep.sections
    assert [(x.by, x.claims, x.reason) for x in ls] == [("claim", ("C2",), "REPLY_UNCOVERED")]


def test_an_uncovered_short_answer_claim_joins_the_short_answer():
    out, p = _answer()
    rep = R.compose(out, p, ScriptedProvider(_reply(short=(("Anyone who accepts a gratification can be punished "
                                                            "with a fine.", ["C2"]),))))
    assert [(x.by, x.claims) for x in rep.short] == [("reply", ("C2",)), ("claim", ("C1",))]


def test_a_sentence_that_drops_its_claims_condition_is_rejected():
    out, p = _answer()
    c2 = R._claims_by_id(out)["C2"]
    blocks = tuple(replace(b, claims=tuple(replace(c, text=c.text + ", other than legal remuneration")
                                           if c.claim_id == "C2" else c for c in b.claims)) for b in out.blocks)
    out = replace(out, blocks=blocks)
    assert "except" in R._keep_words(R._claims_by_id(out)["C2"].text) and c2.claim_id == "C2"
    rep = R.compose(out, p, ScriptedProvider(_reply(sections=(("What the punishment is", (
        ("Anyone who accepts a gratification can be punished with a fine.", ["C2"]),)),))))
    assert any(v[2] and v[2].startswith("REPLY_CONDITION") for v in rep.verdicts)
    (h, ls), = rep.sections
    assert [(x.by, x.claims) for x in ls] == [("claim", ("C2",))]


@pytest.mark.parametrize("raw,code", [
    ("not json", "SCHEMA_INVALID"),                 # t0.parse: not JSON is a schema failure
    (json.dumps({"short_answer": []}), "SCHEMA_INVALID"),
    (_reply(short=(("Anyone who accepts a gratification shall be punished.", ["C9"]),)), "SCHEMA_INVALID"),
])
def test_a_reply_that_cannot_be_read_falls_back_to_the_verified_claims(raw, code):
    out, p = _answer()
    rep = R.compose(out, p, ScriptedProvider(raw))
    assert rep.composed and rep.failure is not None
    assert rep.failure == code, rep.failure
    shown = {i for x in _shown(rep) for i in x.claims}
    assert shown == {"C1", "C2"} and all(x.by == "claim" for x in _shown(rep))


def test_the_model_down_composes_from_the_verified_claims_and_never_retries():
    out, p = _answer()
    prov = ScriptedProvider(ProviderFailure("PROVIDER_UNAVAILABLE", "down"))
    rep = R.compose(out, p, prov)
    assert rep.composed and rep.failure == "PROVIDER_UNAVAILABLE" and len(prov.seen) == 1
    assert {i for x in _shown(rep) for i in x.claims} == {"C1", "C2"}


def test_a_truncated_reply_is_not_read():
    out, p = _answer()
    rep = R.compose(out, p, ScriptedProvider(ProviderCompletion(text=_reply(), finish="length", model="m")))
    assert rep.composed and rep.failure == "TRUNCATED"


# ------------------------------------------------------------------------------------------------ the question back

def test_a_question_about_the_place_the_scope_gives_is_never_asked():
    out, p = _answer()                                              # the packet's territory is Punjab
    q = dict(fact="F1", text="Which province do you live in?", options=["Punjab", "Sindh"])
    rep = R.compose(out, p, ScriptedProvider(_reply(question=q)))
    assert ("question_back", "reject", "asks the place the scope already gives") in rep.verdicts
    assert rep.question["fact"] == "F1" and "province" not in rep.question["text"].lower()   # the record's own


def test_a_plain_question_back_is_kept_with_its_options():
    out, p = _answer()
    q = dict(fact="F1", text="Was the payment taken by a government official?", options=["Yes", "No"])
    rep = R.compose(out, p, ScriptedProvider(_reply(question=q)))
    assert rep.question == q


# ------------------------------------------------------------------------------------------------ limits, not found

def test_a_cited_provisos_words_reach_the_reader_from_the_record():
    out, p = _answer()
    proviso = "Provided that nothing in this section shall apply to a gratification returned within seven days."
    items = list(p.items)
    items[0] = replace(items[0], text=items[0].text + "\n" + proviso)
    p2 = replace(p, items=tuple(items))
    lims = R.limits_of(out, p2)
    assert [(x.id, x.handle, x.text) for x in lims] == [("L1", "E1", proviso)]
    rep = R.composed(out, p2, lims)
    assert [(x.text, x.by) for x in rep.limits] == [(proviso, "record")]


def test_a_limit_a_claim_already_quotes_is_not_repeated():
    out, p = _answer()
    q = R._claims_by_id(out)["C2"].quotes[0].text
    items = list(p.items)
    items[0] = replace(items[0], text="Provided that " + q)
    assert R.limits_of(out, replace(p, items=tuple(items))) == ()


def test_not_found_is_plain_and_never_names_a_law_the_answer_does_not_cite():
    out, p = _answer()
    cl = lambda cid, t: replace(out.blocks[0].claims[0], claim_id=cid, text=t, citations=())  # noqa: E731
    from nizam.generation.t4 import VerifiedAnswer  # noqa: F401
    blk = replace(out.blocks[0], kind="coverage_limit", claims=(
        cl("C8", "The evidence provided does not include the punishment for a private person."),
        cl("C9", "The Pakistan Penal Code s. 171E is not in the evidence")))
    items = list(p.items) + [replace(p.items[1], label="Punjab Anti-Bribery Rules, 1990, r. 3")]
    p2 = replace(p, items=tuple(items))
    out2 = replace(out, blocks=out.blocks + (blk,))
    lines = R.not_found_lines(out2, p2)
    assert lines[0] == "The laws found do not include the punishment for a private person."
    blk3 = replace(blk, claims=(cl("C8", "The Punjab Anti-Bribery Rules were not applied here."),))
    assert R.not_found_lines(replace(out, blocks=out.blocks + (blk3,)), p2) == ()


# ------------------------------------------------------------------------------------------------ replay (INV-3)

def test_a_stored_reply_rejudges_to_the_same_verdicts():
    out, p = _answer()
    rep = R.compose(out, p, ScriptedProvider(_reply(short=(("Anyone who accepts a gratification is always punished.",
                                                            ["C1"]),))))
    again = R.rejudge(out, p, rep.record())
    assert again.prompt_sha256 == rep.prompt_sha256 and again.verdicts == rep.verdicts
    assert [x.text for x in _shown(again)] == [x.text for x in _shown(rep)]


@pytest.mark.parametrize("raw,want", [
    ("The evidence provided does not include a notice period.", "The laws found do not include a notice period."),
    ("the evidence is silent on costs", "The laws found are silent on costs"),
    ("The evidence contains no rule on interest.", "The laws found contain no rule on interest."),
    ("The evidence given addresses only eviction.", "The laws found address only eviction."),
])
def test_the_machines_words_about_the_evidence_become_the_readers(raw, want):
    assert R.plain(raw) == want


# ------------------------------------------------------------------------------------------------ check /2

def test_a_claim_split_across_two_sentences_is_judged_whole():
    out, p = _answer()
    c2 = R._claims_by_id(out)["C2"]
    blocks = tuple(replace(b, claims=tuple(replace(c, text=c.text + ", other than legal remuneration")
                                           if c.claim_id == "C2" else c for c in b.claims)) for b in out.blocks)
    out = replace(out, blocks=blocks)
    rep = R.compose(out, p, ScriptedProvider(_reply(sections=(("What the punishment is", (
        ("Anyone who accepts a gratification can be punished with a fine.", ["C2"]),
        ("This is except where the payment is legal remuneration.", ["C2"]))),))))
    (h, ls), = rep.sections
    assert [x.by for x in ls] == ["reply", "reply"] and c2.claim_id == "C2", rep.verdicts


def test_the_writers_id_tags_are_not_shown_and_an_id_in_a_sentence_fails():
    out, p = _answer()
    rep = R.compose(out, p, ScriptedProvider(_reply(short=(
        ("Yes. Anyone who accepts a gratification shall be punished. [C1]", ["C1"]),
        ("Anyone who accepts a gratification can be punished with a fine, as C2 says.", ["C2"])))))
    assert rep.short[0].text == "Yes. Anyone who accepts a gratification shall be punished." and rep.short[0].by == "reply"
    assert rep.short[1].by == "claim" and rep.short[1].reason.startswith("REPLY_SYSTEM_WORDS")


def test_roman_urdu_and_urdu_script_are_not_shown():
    assert R._not_english("Agar aap ne kiraya nahi diya to woh aap ko nikal sakta hai") == "Roman Urdu"
    assert R._not_english("کرایہ دار کو نکالا جا سکتا ہے") == "not in English script"
    assert R._not_english("Your landlord can apply to the Controller if the rent is 15 days late.") is None


def test_a_sentence_said_twice_is_shown_once():
    out, p = _answer()
    s = "Anyone who accepts a gratification can be punished with a fine."
    rep = R.compose(out, p, ScriptedProvider(_reply(sections=(("What the punishment is", ((s, ["C2"]),)),),
                                                    next_steps=((s, ["C2"]),))))
    assert [x.text for x in _shown(rep)].count(s) == 1
    assert ("next_steps#1", "repeat", None) in rep.verdicts


def test_a_reply_is_never_without_a_short_answer():
    out, p = _answer()
    out = replace(out, blocks=tuple(replace(b, kind="rule") if b.kind == "short_answer" else b for b in out.blocks))
    rep = R.compose(out, p, ScriptedProvider(_reply(short=(("You should report it to the police.", ["C1"]),))))
    assert rep.short and rep.short[0].claims


# ------------------------------------------------------------------------------------------------ check /3

def test_a_later_line_that_adds_nothing_is_a_repeat_and_one_that_adds_anything_is_not():
    a = R._adds("Your landlord must apply to the Controller for an eviction order within 60 days.") + ({"C1"},)
    same = "The law requires your landlord to apply to the Controller for an eviction order."
    assert R._repeats(R._adds(same) + ({"C1"},), a)
    assert not R._repeats(R._adds(same) + ({"C2"},), a)                                    # another claim's ground
    assert not R._repeats(R._adds("Your landlord must apply to the Controller for eviction within 15 days.") + ({"C1"},), a)
    assert not R._repeats(R._adds("Your landlord must not apply to the Controller for eviction.") + ({"C1"},), a)
    assert not R._repeats(R._adds("Your landlord must apply to the Controller unless you agree.") + ({"C1"},), a)


def test_the_first_next_step_stays_even_when_a_section_said_it():
    out, p = _answer()
    s = "Anyone who accepts a gratification can be punished with a fine."
    r = "A person who accepts a gratification can be punished with a fine."
    prov = ScriptedProvider(_reply(sections=(("The punishment", ((s, ["C2"]),)),), next_steps=((r, ["C2"]),)))
    rep = R.compose(out, p, prov)
    assert [x.text for x in rep.next_steps] == [r]


def test_a_limit_that_opens_a_list_carries_it_or_is_not_shown():
    head = "Provided further that the Court shall direct that any person shall be released on bail\u2014"
    nodes = [head, "(a) who has been detained for a period exceeding one year; or", "(b) who is a woman.", "(5) Next."]
    assert R._limit_text(nodes[:3] + ["Explanation."], 0) == " ".join(nodes[:3])
    assert R._limit_text([head, "Explanation."], 0) is None
    assert R._limit_text(["Provided that any person under sixteen 5[or any woman] be released on bail [:]6]"], 0) == \
        "Provided that any person under sixteen or any woman be released on bail :"


def test_a_saving_for_cases_pending_when_an_old_law_commenced_is_spent():
    t = "Provided that nothing in this section shall apply in the cases pending on the commencement of this Ordinance."
    assert R._spent(t, "Sind Rented Premises Ordinance, 1979", "2026-12-27")
    assert not R._spent(t, "Some Rent Act, 2025", "2026-12-27")
    assert not R._spent("Provided that rent is paid in 15 days.", "Sind Rented Premises Ordinance, 1979", "2026-12-27")


def test_the_writers_view_of_its_packet_is_reworded():
    assert R.plain("The fee is set by regulations that are not before you.") == \
        "The fee is set by regulations that are not among the laws found."
    assert R.plain("The court shall not before you are heard decide.") == "The court shall not before you are heard decide."


def test_a_writer_that_asks_nothing_asks_nothing():
    out, p = _answer()
    out = replace(out, missing_facts=(("F1", "Is the property a hotel?"),))
    assert R.compose(out, p, ScriptedProvider(_reply())).question is None


def test_a_claim_stated_twice_loses_its_second_copy_and_nothing_else_is_forgiven():
    from nizam.generation import t0
    d = dict(blocks=[dict(block_id="B1", kind="rule", claims=[dict(claim_id="C1", text="x"), dict(claim_id="C2", text="x")]),
                     dict(block_id="B2", kind="rule", claims=[dict(claim_id="C3", text="x")])])
    rep = [(c, "SUPPORT_INVALID", f"{c}: {t0.REPEATED}") for c in ("C2", "C3")]
    kept, dropped = t0.drop_repeats(d, rep)
    assert [c["claim_id"] for b in kept["blocks"] for c in b["claims"]] == ["C1"] and [w[0] for w in dropped] == ["C2", "C3"]
    assert t0.drop_repeats(d, rep + [("C1", "SUPPORT_INVALID", "C1: no support")]) is None
    assert t0.drop_repeats(d, []) is None


# ------------------------------------------------------------------------------------------------ policy /4: yes or no

@pytest.mark.parametrize("q,kind", [
    ("Can my landlord in Karachi evict me without notice?", "polar"),
    ("I'm 14 days late on rent. My agreement says I pay on the 1st. Can he throw me out?", "polar"),
    ("If rent is late, can he evict me?", "polar"), ("When rent is late, can he evict me?", "polar"),
    ("Kya shohar dusri shadi kar sakta hai?", "polar"),
    ("Meri baatein phaila raha hai, kya yeh jurm hai?", "polar"), ("Shohar kharcha nahi deta, biwi kya kar sakti hai?", "any"),
    ("\u06a9\u06cc\u0627 \u06cc\u06c1 \u062c\u0631\u0645 \u06c1\u06d2\u061f", "polar"), ("Kya saza hai?", "any"),
    ("What is the punishment for theft?", "wh"), ("How many hours a week can a factory worker be made to work?", "wh"),
    ("The police refused to register my FIR. What does the law allow me to do?", "wh"),
    ("Can he evict me, and what can I do?", "any"), ("landlord eviction notice", "any"),
])
def test_the_questions_own_form_decides_whether_yes_or_no_is_offered(q, kind):
    got = R.answer_types(q)
    assert ("yes" in got, "direct" in got) == {"polar": (True, False), "wh": (False, True), "any": (True, True)}[kind]


@pytest.mark.parametrize("q,said,shown", [
    ("A teacher beats students with a stick. Is that allowed?", "Yes, beating students with a stick is not allowed.",
     "Beating students with a stick is not allowed."),
    ("Is lending on interest allowed?", "Yes, it is prohibited.", "It is prohibited."),
    ("Can my husband marry again?", "Yes, he may, but he cannot do so without permission.", None),
    ("Is it a crime to share photos?", "Yes, it is prohibited.", None),
    ("Can he not refuse?", "Yes, he cannot refuse.", None), ("Is that allowed?", "No, it is not allowed.", None),
    ("Can he evict me?", "He may apply to the Controller.", None),
    ("Do I still have to pay the interest?", "Yes, your obligation to pay interest stands extinguished.",
     "Your obligation to pay interest stands extinguished."),
    ("Does the sale have to be registered?", "Yes, the sale has to be registered.", None),
])
def test_a_yes_that_its_own_sentence_forbids_is_taken_off_and_none_is_ever_added(q, said, shown):
    assert R._opener_agrees(q, [(said, ("C1",))]) == [(shown or said, ("C1",))]


def test_a_failed_next_step_goes_to_the_laws_own_words_not_under_next_steps():
    out, p = _answer()
    prov = ScriptedProvider(_reply(next_steps=(("You should report the official with a fine.", ["C2"]),)))
    rep = R.compose(out, p, prov)
    assert rep.next_steps == () and any("C2" in x.claims for x in _shown(rep))


def test_the_laws_found_keeps_its_verb_after_but():
    assert R.plain("The evidence provided covers eviction but does not include notice.") == \
        "The laws found cover eviction but do not include notice."


def test_an_explanation_of_an_official_comes_from_the_law_or_is_refused():
    src = ["The notice is delivered to the Chairman, who shall constitute an Arbitration Council.",
           "The landlord shall apply to the Controller, who may order eviction of the tenant."]
    assert R._added_gloss("The Chairman is the head of the local union council where the marriage was registered.", src)
    assert R._added_gloss("On a complaint to a Sessions Judge, who is a senior judge in the district court system.", src)
    assert R._added_gloss("He must apply to the Controller (the official who decides eviction).", src) is None \
        or "eviction" not in R._added_gloss("He must apply to the Controller (the official who decides eviction).", src)
    assert R._added_gloss("The Chairman shall constitute an Arbitration Council.", src) is None


def test_the_label_follows_the_words_the_reader_sees_and_is_written_after_them():
    out, p = _answer()
    s = R.schema(["C1"], [])
    assert list(s["properties"])[:2] == ["short_answer", "answer_type"]
    rep = R.compose(out, p, ScriptedProvider(_reply(answer_type="no")))
    assert rep.short[0].text.startswith("Yes") and rep.answer_type == "yes"


def test_an_opening_that_leans_on_the_sentence_before_it_stands_alone():
    out, p = _answer()
    rep = R.compose(out, p, ScriptedProvider(_reply(answer_type="direct", short=(
        ("What the law does say is that anyone who accepts a gratification shall be punished.", ["C1"]),))))
    assert rep.short[0].text == "Anyone who accepts a gratification shall be punished."


@pytest.mark.parametrize("text,claims,missing", [
    ("No, your landlord cannot evict you without notice.",
     ["A tenant cannot be evicted except in accordance with the Ordinance."], "notice"),
    ("No, he cannot marry again without the Council's permission.",
     ["No man shall contract another marriage except with the previous permission in writing of the Council."], None),
    ("Your landlord cannot evict you without following the Ordinance.",
     ["A tenant cannot be evicted except in accordance with the Ordinance."], None),
    ("The court cannot decide the case without you.", ["The court shall hear both sides."], None),
    ("No action can be taken without a hearing.", ["The Authority may eject an occupant."], "hearing"),
    ("You can be dismissed without notice.", ["A temporary employee may be dismissed."], None),
])
def test_what_cannot_be_done_without_a_thing_is_a_thing_the_claims_name(text, claims, missing):
    got = R._without_unstated(text, claims)
    assert got == missing


def test_the_law_tells_the_tenant_to_pay_never_the_landlord():
    law = ["the Controller shall direct the tenant to pay all the rent claimed from him"]
    assert R._party_swapped("The law may require the landlord to be told to pay the arrears.", law)
    assert R._party_swapped("The Controller may order the landlord to pay the rent.", law)
    assert R._party_swapped("The tenant is directed to pay all the rent.", law) is None
    assert R._party_swapped("The Controller may order you to pay the rent.", law) is None


def test_failed_to_pay_is_a_negation_and_an_unnegated_claim_still_is_not():
    assert R._NEGATES.search("if the tenant has failed to pay rent within fifteen days")
    assert not R._NEGATES.search("the Controller may order eviction on the failure of a drain")
