"""The wider trial (D-429): three roles, three lengths, objections at any moment, the law beside the scene, and hints."""
import random
import re

import pytest
from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.main import create_app

ROLES, LENGTHS, LEVELS = ("defence", "prosecution", "judge"), ("short", "medium", "long"), ("low", "medium", "hard")


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    with TestClient(create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path_factory.mktemp("roles"),
                                        monitor_dir=tmp_path_factory.mktemp("monitor")))) as test_client:
        yield test_client


def _new(client, **request):
    return client.post("/sessions", json=request).json()


def _act(client, state, expect=200, **action):
    response = client.post(f"/sessions/{state['session_id']}/actions", json=action)
    assert response.status_code == expect, response.text
    return response.json()


def _option(state, kind):
    return next((item for item in state["available_actions"] if item["type"] == kind), None)


def _store(client):
    return client.app.state.trial_store


def _with(client, wanted, **request):
    """A hearing whose drawn case variables are the wanted ones; the draw is seeded by the session id."""
    for _ in range(300):
        state = _new(client, **request)
        store = _store(client)
        if wanted.items() <= store.case.draw(state["session_id"], state["difficulty"]).items():
            return state
    raise AssertionError(f"no hearing drew {wanted}")


def _until(client, state, stop, objections=False):
    for _ in range(200):
        if stop(state):
            return state
        state = _step(client, state, random.Random(state["session_id"]), objections)
    raise AssertionError("the hearing never got there")


CLOSING = {"defence": "My Lord, the identification is unsafe: she never saw his face. The chain is broken, the tower covers his home. The FIR and the investigation are doubtful.",
           "prosecution": "My Lord, the motive is proved. The circumstances form one complete chain. She knew him by sight. The discrepancies are minor."}


def _step(client, state, rng, objections=False):
    """One act of a simple player: lets questions run, asks what the file suggests, moves on."""
    kinds = {item["type"]: item for item in state["available_actions"] if item["enabled"]}
    if "RULE" in kinds and "NO_OBJECTION" not in kinds:
        return _act(client, state, type="RULE", subtype=rng.choice(["SUSTAINED", "OVERRULED"]))
    if objections and "OBJECTION" in kinds and state["pending_question"] and rng.random() < .4:
        return _act(client, state, type="OBJECTION", subtype=rng.choice(kinds["OBJECTION"]["subtypes"]))
    if "NO_OBJECTION" in kinds:
        return _act(client, state, type="NO_OBJECTION")
    silent = state["examination_phase"] == "chief" and not any(entry["witness_id"] == state["witness_id"] for entry in state["testimony"])
    if "ASK_QUESTION" in kinds and kinds["ASK_QUESTION"]["choices"] and (silent or rng.random() < .85):
        return _act(client, state, type="ASK_QUESTION", question_id=rng.choice(kinds["ASK_QUESTION"]["choices"])["id"])
    if "END_EXAMINATION" in kinds:
        return _act(client, state, type="END_EXAMINATION")
    if "PUT_CIRCUMSTANCES" in kinds:
        return _act(client, state, type="PUT_CIRCUMSTANCES", choices=[item["id"] for item in kinds["PUT_CIRCUMSTANCES"]["choices"]])
    if "PRONOUNCE" in kinds:
        grounds = [item["id"] for item in kinds["PRONOUNCE"]["choices"]][:4]
        return _act(client, state, type="PRONOUNCE", subtype=rng.choice(["ACQUIT", "LIFE", "DEATH"]), choices=grounds, text="The Court has weighed both sides.")
    if "SUBMIT_CLOSING" in kinds:
        return _act(client, state, type="SUBMIT_CLOSING", text=CLOSING[state["role"]])
    for kind in ("CALL_WITNESS", "NEXT_WITNESS", "CALL_DEFENCE_WITNESS" if rng.random() < .5 else "NO_DEFENCE_EVIDENCE", "NO_DEFENCE_EVIDENCE"):
        if kind in kinds:
            return _act(client, state, type=kind)
    raise AssertionError(f"nothing to do at {state['stage']}: {sorted(kinds)}")


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("length", LENGTHS)
def test_every_role_and_length_runs_to_a_judgment_whose_every_citation_is_a_record(client, role, length):
    for level in LEVELS:
        state = _new(client, role=role, length=length, difficulty=level)
        rng = random.Random(level + role)
        seen = []
        for _ in range(200):
            if state["stage"] == "complete":
                break
            state = _step(client, state, rng, objections=True)
            seen += state["events"]
            for event in state["events"]:
                assert event["text"].strip() and "{" not in event["text"] and ".." not in event["text"].replace("...", ""), event
        assert state["stage"] == "complete" and state["available_actions"] == []
        judgment = state["judgment"]
        assert judgment["outcome"] in {"acquitted", "life", "death"} and judgment["authorities"]
        assert (state["appeal"] is not None) == (role == "judge")
        speakers = {event["speaker_id"] for event in seen}
        assert {member["id"] for member in state["cast"] if member["state"] == "done"} <= speakers
        assert "accused_01" in speakers


def test_the_order_of_arguments_turns_on_whether_the_defence_led_evidence(client):
    """s.265-G: without defence evidence the State first and the defence last; with it, the other way round."""
    for calls, last in ((False, "defence_01"), (True, "prosecutor_01")):
        state = _until(client, _new(client, length="medium"), lambda s: s["stage"] == "defence_evidence")
        assert _option(state, "CALL_DEFENCE_WITNESS")["note"] and _option(state, "NO_DEFENCE_EVIDENCE")["note"]
        state = _act(client, state, type="CALL_DEFENCE_WITNESS" if calls else "NO_DEFENCE_EVIDENCE")
        assert calls == (state["witness_id"] == "witness_05")
        state = _until(client, state, lambda s: s["stage"] == "closing")
        state = _act(client, state, type="SUBMIT_CLOSING", text=CLOSING["defence"])
        argued = [event["speaker_id"] for event in state["events"] if event["type"] in {"StudentSpeak", "LawyerSpeak"}]
        assert argued[-1] == last


def _to_flawed(client, flaws, **request):
    """A hearing at a State question on which one of these objections lies."""
    for _ in range(60):
        state = _act(client, _new(client, **request), type="CALL_WITNESS")
        while state["pending_question"]:
            plan = _store(client).case.plans[state["witness_id"]]
            if plan.questions[state["pending_question"]["id"]].flaw in flaws:
                return state
            state = _act(client, state, type="NO_OBJECTION")
    raise AssertionError(f"no question with {flaws}")


def test_the_objections_are_always_in_view_and_say_why_when_they_cannot_be_used(client):
    state = _act(client, _new(client), type="CALL_WITNESS")
    while state["pending_question"]:
        assert _option(state, "OBJECTION")["enabled"]
        state = _act(client, state, type="NO_OBJECTION")
    assert _option(state, "OBJECTION")["enabled"]  # her last answer in chief can still be objected to
    state = _act(client, state, type="ASK_QUESTION", text="Could you see his face?")
    option = _option(state, "OBJECTION")
    assert option["enabled"] is False and option["note"] and option["subtypes"]
    _act(client, state, expect=422, type="OBJECTION", subtype="LEADING")


def test_an_objection_after_the_answer_strikes_out_hearsay_but_comes_too_late_for_a_leading_question(client):
    state = _to_flawed(client, {"HEARSAY"}, difficulty="hard")
    question_id = state["pending_question"]["id"]
    state = _act(client, state, type="NO_OBJECTION")
    assert any(entry["fact_id"] == "witness.residents_said" for entry in state["testimony"])
    waiting = state["pending_question"]
    state = _act(client, state, type="OBJECTION", subtype="HEARSAY", question_id=question_id)
    assert [event["type"] for event in state["events"]] == ["Objection", "JudgeRuling"]
    assert state["events"][1]["metadata"]["outcome"] == "struck" and state["struck"] == ["witness.residents_said"]
    assert not any(entry["fact_id"] == "witness.residents_said" for entry in state["testimony"])
    assert state["pending_question"] == waiting  # State counsel's next question is still before her
    assert "J-LATE" in [card["id"] for card in state["law_cards"]]

    state = _to_flawed(client, {"LEADING"}, difficulty="hard")
    question_id = state["pending_question"]["id"]
    state = _act(client, state, type="NO_OBJECTION")
    kept = state["testimony"]
    state = _act(client, state, type="OBJECTION", subtype="LEADING", question_id=question_id)
    assert state["events"][1]["metadata"]["outcome"] == "too_late" and state["testimony"] == kept
    assert state["objection_record"][-1]["outcome"] == "too_late"


def test_the_player_as_state_counsel_may_not_lead_and_the_defence_objects(client):
    objected = 0
    for _ in range(40):
        state = _act(client, _new(client, role="prosecution", difficulty="hard"), type="CALL_WITNESS")
        assert state["pending_question"] is None and _option(state, "ASK_QUESTION")
        opening = _option(state, "ASK_QUESTION")["choices"]
        assert [item["id"] for item in opening] == ["chief.introduction"]
        state = _act(client, state, type="ASK_QUESTION", question_id=opening[0]["id"])
        plan = _store(client).case.plans["witness_01"]
        leading = next((item for item in _option(state, "ASK_QUESTION")["choices"] if plan.questions[item["id"]].flaw == "LEADING"), None)
        if leading is None:
            continue
        state = _act(client, state, type="ASK_QUESTION", question_id=leading["id"])
        kinds = [(event["type"], event["speaker_id"]) for event in state["events"]]
        if ("Objection", "defence_01") in kinds:
            assert kinds[-1] == ("JudgeRuling", "judge_01") and not any(kind == "WitnessSpeak" for kind, _ in kinds)
            # the question put again properly is now in the file
            assert leading["id"] + "#rephrased" in {item["id"] for item in _option(state, "ASK_QUESTION")["choices"]}
            state = _act(client, state, type="ASK_QUESTION", question_id=leading["id"] + "#rephrased")
            assert state["events"][-1]["type"] == "WitnessSpeak"
            objected += 1
    assert objected


def test_state_counsel_must_ask_something_before_closing_the_chief_and_a_witness_given_up_tells_against_the_state(client):
    state = _act(client, _new(client, role="prosecution", length="medium"), type="CALL_WITNESS")
    _act(client, state, expect=422, type="END_EXAMINATION")
    closing = _option(state, "END_EXAMINATION")  # the move stays in view, quiet, and says why
    assert not closing["enabled"] and closing["note"]
    state = _until(client, state, lambda s: s["stage"] == "between")
    state = _act(client, state, type="GIVE_UP_WITNESS")
    assert "QSO-129" in [card["id"] for card in state["law_cards"]]
    state = _until(client, state, lambda s: s["stage"] == "complete")
    assert any("gave the witness up" in item["text"] for item in state["judgment"]["findings"])
    assert any(item["id"] == "QSO-129" for item in state["judgment"]["authorities"])


def test_the_judge_rules_and_the_hearing_follows_the_ruling_even_when_the_law_does_not(client):
    right = wrong = 0
    for _ in range(40):
        state = _act(client, _new(client, role="judge", length="medium", difficulty="hard"), type="CALL_WITNESS")
        while state["stage"] == "examination" and not state["ruling_request"]:
            state = _act(client, state, type="NO_OBJECTION")
        if state["stage"] != "examination":
            continue
        _act(client, state, expect=422, type="NO_OBJECTION")  # an objection waits on the ruling, and nothing else
        plan = _store(client).case.plans[state["witness_id"]]
        request = state["ruling_request"]
        lies = plan.rule(plan.questions[request["question_id"]], request["ground"], state["cross_topics"]).outcome == "sustained"
        answered = len(state["testimony"])
        overrule_what_lies = lies and right > wrong
        decision = "OVERRULED" if overrule_what_lies or not lies else "SUSTAINED"
        state = _act(client, state, type="RULE", subtype=decision)
        entry = state["objection_record"][-1]
        assert entry["by"] == "judge" and entry["correct"] == (not overrule_what_lies)
        assert state["events"][0]["type"] == "JudgeRuling" and state["ruling_request"] is None or state["pending_question"]
        if decision == "OVERRULED":
            assert len(state["testimony"]) > answered
        right, wrong = right + (not overrule_what_lies), wrong + overrule_what_lies
        if right and wrong:
            return
    raise AssertionError("the hearings never gave both rulings")


def test_the_defence_puts_its_exhibits_in_when_it_first_rises_to_cross_examine_and_only_once(client):
    for role in ("prosecution", "judge"):
        state, shown = _new(client, role=role, length="medium"), []
        for _ in range(200):
            if state["stage"] == "complete":
                break
            state = _step(client, state, random.Random(state["session_id"]))
            shown += [(state["witness_id"], state["examination_phase"]) for event in state["events"] if event["type"] == "EvidencePresented"]
            if state["stage"] == "examination" and state["examination_phase"] == "chief":
                assert not shown or state["witness_id"] != "witness_01"   # the State has not finished with its first witness
        assert len(shown) == 2 and {item[0] for item in shown} == {"witness_01"}


def test_the_judges_own_question_is_never_objected_to(client):
    state = _until(client, _new(client, role="judge", length="medium"), lambda s: s["examination_phase"] == "cross" and not s["ruling_request"])
    waiting = state["pending_question"]
    state = _act(client, state, type="ASK_QUESTION", text="What did you tell the police the next morning?")
    assert [event["type"] for event in state["events"]] == ["JudgeSpeak", "WitnessSpeak"]
    assert state["pending_question"] == waiting
    assert state["testimony"][-1]["by"] == "judge"


def _judges_hearing(client, verdict, put=None, level="medium"):
    state = _until(client, _new(client, role="judge", length="medium", difficulty=level), lambda s: s["stage"] == "statement")
    every = [item["id"] for item in _option(state, "PUT_CIRCUMSTANCES")["choices"]]
    state = _act(client, state, type="PUT_CIRCUMSTANCES", choices=every if put is None else put)
    state = _until(client, state, lambda s: s["stage"] == "judgment")
    grounds = [item["id"] for item in _option(state, "PRONOUNCE")["choices"]]
    _act(client, state, expect=422, type="PRONOUNCE", subtype=verdict, choices=[])  # a judgment states what it rests on
    return _act(client, state, type="PRONOUNCE", subtype=verdict, choices=grounds[:3], text="These are my reasons.")


def test_the_high_court_reads_the_judges_judgment_against_the_record(client):
    for verdict in ("ACQUIT", "LIFE", "DEATH"):
        state = _judges_hearing(client, verdict)
        judgment, appeal = state["judgment"], state["appeal"]
        assert judgment["outcome"] == {"ACQUIT": "acquitted", "LIFE": "life", "DEATH": "death"}[verdict]
        assert "These are my reasons." in judgment["paragraphs"]
        margin = max(1, round(judgment["acquit_at"] * .15))  # near the line, either view stands
        if verdict == "ACQUIT":
            assert appeal["outcome"] == ("set_aside" if judgment["doubt"] < judgment["life_at"] - margin else "upheld")
        elif judgment["doubt"] >= judgment["acquit_at"] + margin:
            assert appeal["outcome"] == "set_aside"
        else:
            assert appeal["outcome"] == ("altered" if verdict == "DEATH" and judgment["doubt"] >= judgment["life_at"] else "upheld")
        assert "CRPC-417" in appeal["authorities"] if verdict == "ACQUIT" else "CRPC-410" in appeal["authorities"]


def test_a_conviction_after_a_bare_examination_of_the_accused_is_sent_back(client):
    state = _judges_hearing(client, "LIFE", put=["why"])
    assert state["appeal"]["outcome"] == "remanded"
    assert state["feedback"]["text"].count("On appeal") == 1


def test_a_guarded_witness_turns_a_question_aside_once_and_then_answers(client):
    state = _with(client, {"composure": "guarded"}, length="medium", difficulty="low")
    state = _until(client, state, lambda s: s["examination_phase"] == "cross")
    assert any(item["id"] == "cross.face" for item in _option(state, "ASK_QUESTION")["choices"])
    state = _act(client, state, type="ASK_QUESTION", question_id="cross.face")
    if state["events"][-1]["type"] == "JudgeRuling":  # State counsel stopped it: not this test's matter
        return
    assert state["events"][-1]["metadata"].get("evasive") == "true" and "witness.no_face" not in {e["fact_id"] for e in state["testimony"]}
    state = _act(client, state, type="ASK_QUESTION", question_id="cross.face")
    assert [event["speaker_id"] for event in state["events"][-2:]] == ["judge_01", "witness_01"]
    assert "witness.no_face" in {e["fact_id"] for e in state["testimony"]}


def test_moving_for_acquittal_too_soon_is_refused_once_and_a_ruined_case_ends_there(client):
    state = _until(client, _new(client, length="medium"), lambda s: _option(s, "MOVE_ACQUITTAL") is not None)
    before = state["testimony"]
    state = _act(client, state, type="MOVE_ACQUITTAL")
    assert state["stage"] != "complete" and _option(state, "MOVE_ACQUITTAL") is None and state["testimony"] == before
    assert "CRPC-265K" in [card["id"] for card in state["law_cards"]]
    # every question the file holds, put to both witnesses
    state = _until(client, _with(client, {"composure": "steady"}, length="medium", difficulty="low"), lambda s: s["examination_phase"] == "cross")
    for _ in range(60):
        choices = (_option(state, "ASK_QUESTION") or {}).get("choices")
        if state["stage"] == "defence_evidence":
            break
        state = _act(client, state, type="ASK_QUESTION", question_id=choices[0]["id"]) if choices else _step(client, state, random.Random(1))
    state = _act(client, state, type="MOVE_ACQUITTAL")
    assert state["stage"] == "complete" and state["judgment"]["outcome"] == "acquitted"
    assert "section 265-K" in state["judgment"]["order"]


def test_a_confession_to_the_police_is_barred_by_its_own_article(client):
    for _ in range(60):
        state = _until(client, _new(client, length="medium", difficulty="hard"),
                       lambda s: s["stage"] != "examination" and s["stage"] != "preparation" or (s["pending_question"] or {}).get("id") == "pw4.chief.confession")
        if (state["pending_question"] or {}).get("id") == "pw4.chief.confession":
            break
    state = _act(client, state, type="OBJECTION", subtype="INADMISSIBLE")
    assert state["events"][1]["metadata"]["outcome"] == "sustained" and state["events"][1]["metadata"]["authority_id"] == "QSO-38"
    assert "QSO-38" in [card["id"] for card in state["law_cards"]]


# ---- the law beside the scene ----------------------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("The charge is under section 302 of the Pakistan Penal Code, 1860.", ["PPC-302"]), ("I rely on Article 71, my Lord.", ["QSO-71"]),
    ("I move under 265-K CrPC.", ["CRPC-265K"]), ("s. 342 was not complied with", ["CRPC-342"]), ("He stood under 200 metres away.", []),
    ("sections 161 and 162 of the Code", ["CRPC-161", "CRPC-162"]), ("302 PPC", ["PPC-302"]), ("Article 10-A of the Constitution", ["CONST-10A"]),
    ("Qanun-e-Shahadat Order, 1984, Article 137", ["QSO-137"]), ("دفعہ 302 تعزیرات پاکستان", ["PPC-302"]), ("Dafa 302 ke tehat", ["PPC-302"]),
    ("her 161 statement", ["CRPC-161"]), ("He came at 8:20 p.m. with 14 others.", []),
])
def test_a_law_named_aloud_is_found_and_a_plain_number_is_not(client, text, expected):
    assert _store(client).cards.named_in(text)[0] == expected


def test_a_law_the_player_names_comes_back_with_its_own_words_without_stopping_the_hearing(client):
    state = _until(client, _new(client), lambda s: s["examination_phase"] == "cross")
    state = _act(client, state, type="ASK_QUESTION", text="Under section 161 of the Code, did you tell the police you could not see his face?")
    card = next(card for card in state["law_cards"] if card["id"] == "CRPC-161")
    assert card["title"] == "Code of Criminal Procedure, 1898, section 161" and card["text"] and len(card["record_id"]) == 36
    assert state["events"][0]["metadata"]["law_ids"].split(",") == ["CRPC-161"]
    assert client.get("/sessions/law", params={"ref": "PPC-302"}).json()["text"].startswith(_store(client).cards.card("PPC-302").text[:40])
    assert client.get("/sessions/law", params={"ref": "nonsense"}).status_code == 422


def test_an_undated_judgment_never_shows_a_date(client):
    cards = _store(client).cards
    for key, item in cards.paragraphs.items():
        detail = cards.card(key).detail
        assert ("date not recorded" in detail) == (not item["decided"]), key


# ---- hints ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", ROLES)
def test_hints_fit_the_moment_and_name_only_laws_on_record(client, role):
    state = _new(client, role=role, length="long")
    stages = set()
    for _ in range(200):
        sheet = client.get(f"/sessions/{state['session_id']}/hints").json()
        for hint in sheet["hints"]:
            assert hint["law"] and all(card["text"] for card in hint["law"]), hint["id"]
            assert not re.search(r"\{|\bJ-[A-Z]", hint["text"])
            if hint["question"]:
                assert hint["question"]["id"] in {item["id"] for item in state["suggestions"]}
        if sheet["hints"]:
            stages.add(state["examination_phase"] or state["stage"])
        if state["stage"] == "complete":
            break
        state = _step(client, state, random.Random(role))
    assert len(stages) >= 3, stages


def test_the_adviser_may_name_only_the_laws_it_was_given(client):
    from service.app.models import StrategyData
    book = _store(client).hints
    data = StrategyData.model_validate({"steps": [{"text": "Press her on the light.", "law_ids": ["J-LIGHT"]}, {"text": "Rely on section 302.", "law_ids": ["J-LIGHT"]},
                                                  {"text": "Use this.", "law_ids": ["PPC-420"]}]})
    assert [step.text for step in book.check_strategy(data, {"J-LIGHT"})] == ["Press her on the light."]
    state = _until(client, _new(client), lambda s: s["examination_phase"] == "cross")
    sheet = client.post(f"/sessions/{state['session_id']}/strategy").json()
    assert sheet["by_model"] and all(hint["law"] for hint in sheet["hints"])


def test_every_hearing_shows_the_variables_it_drew_and_no_others(client):
    short, long = _new(client), _new(client, length="long")
    assert {item["id"] for item in short["variables"]} == {"prosecutor", "bench"}
    assert {item["id"] for item in long["variables"]} == {"fir", "recovery", "cctv", "prosecutor", "bench", "composure", "alibi"}
    drawn = {tuple(sorted(_store(client).case.draw(f"s{n}", "medium").items())) for n in range(60)}
    assert len(drawn) > 25


def test_the_story_and_the_options_follow_the_role(client):
    options = client.get("/sessions/options").json()
    assert [item["id"] for item in options["roles"]] == list(ROLES) and [item["id"] for item in options["lengths"]] == list(LENGTHS)
    told = {role: client.get("/sessions/story", params={"role": role}).json() for role in ROLES}
    assert told["judge"]["beats"][-1]["kicker"] == "YOU ARE THE JUDGE" and told["prosecution"]["beats"][-1]["kicker"] == "YOU ARE THE STATE"
    assert told["defence"]["charge"] == told["judge"]["charge"]


def test_a_card_draws_the_prints_rule_as_a_dash_and_changes_no_word():
    from service.app.law_cards import as_shown
    assert as_shown("__ (1) Any person accused") == "(1) Any person accused"
    assert as_shown("period of detention.__ Where a Court") == "period of detention.— Where a Court"
    assert as_shown("shall, subject to __ (a) the rules") == "shall, subject to— (a) the rules"
    assert as_shown("Oral evidence must be direct") == "Oral evidence must be direct"
    assert as_shown("under this Chapter 3[or any police-officer]") == "under this Chapter [or any police-officer]"
    assert as_shown("__ 1[2[* * *], any Magistrate") == "[[* * *], any Magistrate"
    assert as_shown("in this behalf 2[:] Provided") == "in this behalf [:] Provided"
    assert as_shown("under section 27[of that Act]") == "under section 27[of that Act]"   # that number is the law's own
