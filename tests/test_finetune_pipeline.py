"""The writer's training-data pipeline (D-207): questions never touch the golden sets; candidates are sampled through the
production adapter path; selection keeps only replies that pass the production checks, best first, and pairs each with
a failure for the preference round."""
from __future__ import annotations

import io
import json

from nizam.generation.packet import to_record
from nizam.generation.providers.fake import ScriptedProvider
from tools.finetune.build_prompts import no_supreme_court_text
from tools.finetune.build_questions import near_gold, question
from tools.finetune.generate_candidates import run
from tools.finetune.select_examples import select

from test_generation_g0 import _packet
from test_generation_g1_render import FakeReader
from test_generation_g2_t4 import _d


def test_a_seed_inside_beside_or_above_a_gold_unit_is_excluded():
    gold = {"fed.act.y1860.s_302"}
    assert near_gold("fed.act.y1860.s_302", gold)
    assert near_gold("fed.act.y1860.s_302.ss_1", gold)                  # inside it
    assert near_gold("fed.act.y1860", gold)                              # contains it
    assert not near_gold("fed.act.y1860.s_303", gold)


def test_questions_take_the_three_forms_people_use():
    q, form = question("Punishment for qatl-i-amd", "302", "Pakistan Penal Code", "pid-a")
    assert form in ("punishment", "lookup")
    if form == "punishment":
        assert q == "What is the punishment for qatl-i-amd?"
    forms = {question("Grounds for eviction", "15", "Punjab Rented Premises Act", f"p{i}")[1] for i in range(40)}
    assert forms >= {"citizen", "professional", "lookup"}


def test_questions_read_as_a_person_asks():
    from tools.finetune.build_questions import askable, tidy_title
    assert tidy_title("The The Land Revenue Act, 1967") == "Land Revenue Act, 1967"
    assert tidy_title("NADIRSHAW EDULJI DINSHAW UNIVERSITY ORDINANCE, 1977") == "Nadirshaw Edulji Dinshaw University " \
        "Ordinance, 1977"
    assert tidy_title("PAK-AUSTRIA FACHHOCHSCHULE ACT, 2020.") == "Pak-Austria Fachhochschule Act, 2020"
    assert tidy_title("CIVIL SERVANTS (AMENDMENT) ACT, PART II") == "Civil Servants (Amendment) Act, Part II"
    for bad in ("driver (BPS-04)", "All the Under Secretaries/Section Officers in S&GAD, Quetta", "Power to make "
                "regulations", "If claim established, possession not to be given", "Ordinance to override other laws",
                "General power to make rules", "Vacancy etc, not to invalidate Acts or proceedings",
                "Directorate General 432[...] Internal Audit"):
        assert not askable(bad), bad
    assert askable("Grounds for eviction") and askable("Punishment for qatl-i-amd")


def test_every_drafting_pattern_gets_its_quota_and_some_questions_are_left_open():
    from tools.finetune.build_questions import patterns_in, pick, question
    assert patterns_in("Provided that the period shall not be less than seven years, subject to section 5") == \
        {"proviso", "not_less_than", "subject_to"}
    assert patterns_in("within thirty days of the order") == {"within_period"}
    plain = [dict(pid=f"p{i}", patterns=set(), shared=False) for i in range(100)]
    rare = [dict(pid=f"r{i}", patterns={"deemed"}, shared=True) for i in range(10)]
    got = pick(plain + rare, 50)                      # the rare pattern sits after 100 plain sections
    assert len(got) == 50 and sum("deemed" in x["patterns"] for x in got) == 4     # 7% of 50
    assert sum(x["open"] for x in got) == 4 and all(x["shared"] for x in got if x["open"])
    assert question("Grounds for eviction", "15", "Rented Premises Act", "p1", open_=True) == \
        ("What does the law say about grounds for eviction?", "open")


def test_candidates_are_sampled_k_times_and_resume_by_question():
    p = dict(qid="tq-1", packet=to_record(_packet()))
    sink = io.StringIO()
    n = run([p], ScriptedProvider(json.dumps(_d()), "not json", json.dumps(_d())), k=3, temperature=0.7, sink=sink,
            done=set())
    rows = [json.loads(x) for x in sink.getvalue().splitlines()]
    assert n == 3 and [r["k"] for r in rows] == [0, 1, 2] and rows[1]["text"] == "not json"
    assert run([p], ScriptedProvider(), k=3, temperature=0.7, sink=io.StringIO(), done={"tq-1"}) == 0


def test_selection_keeps_the_best_verified_reply_and_pairs_it_with_a_failure():
    packet = _packet()
    prompts = {"tq-1": dict(qid="tq-1", messages=[{"role": "system", "content": "s"}, {"role": "user", "content": "u"}],
                            packet=to_record(packet))}
    good = json.dumps(_d())
    forged = json.loads(good)
    forged["blocks"][0]["claims"][0]["support"][0]["handle"] = "E9"
    cands = [dict(qid="tq-1", k=0, text="not json", finish="stop"),
             dict(qid="tq-1", k=1, text=good, finish="stop"),
             dict(qid="tq-1", k=2, text=json.dumps(forged), finish="stop")]
    sft, dpo, report = select(prompts, cands, FakeReader())
    assert len(sft) == 1 and sft[0]["messages"][-1] == {"role": "assistant", "content": good}
    assert len(dpo) == 1 and dpo[0]["chosen"] == good and dpo[0]["rejected_reason"].startswith("T0")
    assert report["candidates_graded"] == 3 and report["yield_rate"] == 1.0
    assert report["outcomes"]["VERIFIED"] == 1


def test_a_prompt_with_no_verified_candidate_gives_no_example():
    prompts = {"tq-2": dict(qid="tq-2", messages=[], packet=to_record(_packet()))}
    sft, dpo, report = select(prompts, [dict(qid="tq-2", k=0, text="not json", finish="stop")], FakeReader())
    assert sft == [] and dpo == [] and report["yield_rate"] == 0.0


def test_a_packet_with_supreme_court_text_is_refused_for_training():
    from dataclasses import replace
    p = _packet()
    sc = replace(p.items[2], facts=(("court", "SC"),))
    assert no_supreme_court_text(p)
    assert not no_supreme_court_text(replace(p, items=p.items[:2] + (sc,)))
