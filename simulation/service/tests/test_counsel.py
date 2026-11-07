import pytest

from service.app.case_rag import CaseRag
from service.app.config import SIMULATION_ROOT
from service.app.counsel import CounselContext, check_reply, premise_alerts, respond, retrieve_authorities
from service.app.packet import CasePacket


@pytest.fixture(scope="module")
def ctx():
    packet = CasePacket.load(SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal")
    return CounselContext(packet, CaseRag(packet))


GOOD = ("The record shows the tower served both addresses, but a broad-area tower is only one link: the sedan, the knife in a shared storeroom and Sana Tariq's "
        "identification, taken with the motive, form the chain that [SC-NAVEED-2021] describes. Which circumstance does the appellant say is unproved, and why does "
        "that doubt survive the other circumstances taken together?")


def test_retrieval_finds_the_record_passage_and_issue_authority(ctx):
    chunks, on_topic = ctx.rag.retrieve("ahmed_appeal", "The CCTV sedan is unidentified", top_k=4)
    assert on_topic and any(c.reference_id == "record.cctv" for c in chunks)
    authorities = retrieve_authorities(ctx.packet, chunks, "The CCTV sedan is unidentified and the chain has a missing link")
    assert "SC-NAVEED-2021" in {a["id"] for a in authorities}


def test_invented_confession_is_an_alert(ctx):
    alerts = premise_alerts(ctx, "It is undisputed that Ahmed confessed to a police officer on the night of the arrest.")
    assert alerts and "no confess" in alerts[0].prompt


def test_invented_figure_is_an_alert(ctx):
    assert premise_alerts(ctx, "The tower's coverage radius was exactly 200 metres, so it could not reach his home.")


def test_unknown_authority_is_an_alert_without_repeating_it_as_fact(ctx):
    alerts = premise_alerts(ctx, "PLD 2026 SC 999 holds that unclear CCTV requires automatic acquittal.")
    assert any("not in the packet" in a.prompt for a in alerts)


def test_true_record_facts_raise_no_alert(ctx):
    assert premise_alerts(ctx, "The knife was recovered from a shared storeroom and the blood was not identified as the deceased's.") == []
    assert premise_alerts(ctx, "Sana Tariq identified Ahmed for the first time at trial with no parade.") == []


def test_check_accepts_a_good_reply_and_keeps_the_marker(ctx):
    text, ids, violations = check_reply(ctx, GOOD, "The tower covers both places.", [])
    assert violations == [] and ids == ["SC-NAVEED-2021"]


def test_check_converts_a_case_name_alias_to_its_marker(ctx):
    text, ids, violations = check_reply(ctx, "As Naveed Asghar says, a complete chain is needed, and the State says the chain is complete here because each circumstance supports the others. Why not?", "x", [])
    assert violations == [] and ids == ["SC-NAVEED-2021"]


@pytest.mark.parametrize("bad", [
    "As held in PLD 2026 SC 999 the conviction stands and the appellant's counsel has no answer to that decision at all whatsoever here.",
    "Section 497 of the code settles the matter and the appellant's counsel cannot get past it in any way whatever, my lord, none at all.",
    "The appellant's counsel is correct that the chain has gaps, but the State still says the circumstances taken together support conviction firmly.",
    "I agree with my learned friend about the tower, but the State's case does not depend on the tower alone as the record plainly shows here.",
    "Okay, the user wants me to roleplay as State counsel so I should write something.",
    "The decision in Mohsin Ali Shah v. Faisal Khan settles this, and the appellant's counsel has no answer to the State's chain of circumstances at all.",
])
def test_check_rejects_citations_flattery_and_thinking(ctx, bad):
    assert check_reply(ctx, bad, "x", [])[2]


def test_role_label_is_stripped(ctx):
    text, ids, violations = check_reply(ctx, "[State counsel]: " + GOOD, "x", [])
    assert violations == [] and not text.startswith("[State counsel]")


def test_unsupported_premise_must_be_called_out(ctx):
    from service.app.counsel import Alert
    alerts = [Alert("The user asserts X but the record does not contain that.", "That assertion is not in the agreed record.")]
    assert check_reply(ctx, GOOD, "x", alerts)[2]
    ok = "The record does not contain any such confession; there is no confession in the agreed record, and the State's case rests on the chain in [SC-NAVEED-2021]. Which link is missing?"
    assert check_reply(ctx, ok, "x", alerts)[2] == []


def test_respond_retries_then_succeeds(ctx):
    replies = iter(["I agree with the appellant's counsel entirely about this and so on and so forth, my lord, as stated.", GOOD])
    out = respond(ctx, lambda system, user: next(replies), [{"speaker": "student", "text": "The sedan is unidentified and the chain has a missing link."}])
    assert out.source == "model" and out.attempts == 2 and out.violations[0]


def test_respond_falls_back_to_packet_text_when_the_model_keeps_failing(ctx):
    out = respond(ctx, lambda system, user: "PLD 2026 SC 999 settles it, absolutely, and I agree with counsel, and that is the whole position of the State here.",
                  [{"speaker": "student", "text": "It is undisputed that Ahmed confessed to a police officer on the night of the arrest."}])
    assert out.source == "fallback"
    assert "no confess" in out.text and "PLD" not in out.text and not check_reply(ctx, out.text, "x", [])[2]


def test_urdu_user_needs_an_urdu_reply(ctx):
    urdu = "جناب عالی، استغاثہ کا مقدمہ صرف قیاس پر مبنی ہے اور سیل ٹاور پورے علاقے کو کور کرتا ہے۔"
    assert any("Urdu" in v for v in check_reply(ctx, GOOD, urdu, [])[2])


def test_a_reply_that_argues_the_appellants_side_is_rejected(ctx):
    bad = "The record confirms the missing links: the sedan is unidentified and the chain is incomplete, so the conviction is unsafe. [SC-NAVEED-2021] requires a complete chain here."
    assert any("appellant's side" in v for v in check_reply(ctx, bad, "x", [])[2])


def test_a_reply_that_copies_an_earlier_one_is_rejected(ctx):
    earlier = [GOOD]
    assert any("repeats" in v for v in check_reply(ctx, GOOD, "x", [], earlier)[2])


def test_false_concession_is_an_alert_even_when_the_words_are_in_the_record(ctx):
    alerts = premise_alerts(ctx, "The State conceded in the trial court that the sedan was not Ahmed's.")
    assert alerts and "concession" in alerts[0].public


def test_one_word_turns_get_the_deterministic_guard(ctx):
    for turn in ("No.", "Hmm. Go on."):
        out = respond(ctx, lambda system, user: pytest.fail("the model must not be called"), [{"speaker": "student", "text": turn}])
        assert out.source == "guard" and "state your submission" in out.text


def test_prompt_carries_the_states_packet_positions(ctx):
    from service.app.counsel import build_prompt, retrieve_state_arguments
    positions = retrieve_state_arguments(ctx.packet, "motive and timing of the sedan")
    assert positions
    system, prompt = build_prompt(ctx, [{"speaker": "student", "text": "motive and timing of the sedan"}], [], [], [], None, positions)
    assert "STATE'S PACKET POSITIONS" in prompt and "LATEST SUBMISSION" in prompt and "FOR THE STATE" in system
