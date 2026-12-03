"""D-257: the cap on hard prompts keeps small families whole, keeps a situation's languages together, and is repeatable"""
from __future__ import annotations

import collections

from tools.finetune.difficulty import CANDIDATES
from tools.finetune.full_export import cap_hard


def items(**strata):
    """stratum -> (groups, prompts per group); one easy prompt beside them"""
    out = [dict(row=dict(qid=f"{s}-{g}-{p}"), tier="hard", source=s, stratum=s, group=f"{s}:{g}")
           for s, (groups, per) in strata.items() for g in range(groups) for p in range(per)]
    return out + [dict(row=dict(qid="easy"), tier="easy", source="v1", stratum="v1", group="v1:easy")]


def test_under_the_cap_nothing_is_left_out():
    rows = items(H1=(3, 3))
    assert cap_hard(rows, 9) == (rows, [])


def test_the_largest_stratum_is_cut_and_the_small_one_is_kept_whole():
    rows = items(H1=(100, 3), H6=(10, 1))
    kept, over = cap_hard(rows, 100)
    by = collections.Counter(i["stratum"] for i in kept if i["tier"] == "hard")
    assert by["H6"] == 10 and by["H1"] == 90 and {i["stratum"] for i in over} == {"H1"}
    assert any(i["tier"] == "easy" for i in kept) and len(kept) + len(over) == len(rows)


def test_a_situation_is_never_split_and_the_cap_is_never_passed():
    kept, over = cap_hard(items(H1=(40, 3), H2=(40, 3)), 100)
    hard = [i for i in kept if i["tier"] == "hard"]
    assert len(hard) <= 100 and not {i["group"] for i in hard} & {i["group"] for i in over}


def test_the_choice_does_not_depend_on_the_input_order():
    rows = items(H1=(50, 3), H2=(20, 1))
    a = {i["row"]["qid"] for i in cap_hard(rows, 60)[0]}
    assert a == {i["row"]["qid"] for i in cap_hard(rows[::-1], 60)[0]}


def test_two_answers_for_every_question():
    assert CANDIDATES == {"easy": 2, "medium": 2, "hard": 2}
