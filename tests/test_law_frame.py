"""D-424: the lists a law prints, whole; what a law applies to; how an application under it is heard. All read from the
record's words, for any law; shown to the reader only from units proved still law."""
from __future__ import annotations

from dataclasses import replace

import pytest

from nizam.generation import reply as R
from nizam.generation.render import hold
from nizam.retrieval import law_frame as LF
from nizam.shared.printed_list import clean, lists_in

from test_generation_g0 import _packet  # noqa: E402
from test_generation_g2_t4 import _d, _verify  # noqa: E402

GROUNDS = """  (1) Where a landlord seeks to evict the tenant he shall apply to the Controller.
  (2) The Controller shall make an order, if he is satisfied that—
    (i) ****]
    (ii) the tenant has failed to pay rent within fifteen days 3[":“provided that he may pay on the first day;”]
    (iii) the tenant has, without the written consent of the landlord—
    (a) handed over the possession to some other person;
    (b) used the premises for another purpose;
    (iv) the tenant has damaged the premises;
    (v) the landlord requires the premises for his own use.
  (3) Where the landlord does not use the premises, the tenant may apply to the Controller."""


def test_a_list_is_read_whole_with_the_nesting_its_labels_print():
    (p,) = lists_in(GROUNDS)
    assert p.opener.startswith("(2) The Controller shall")
    assert [(i.depth, i.label) for i in p.items] == [(0, "ii"), (0, "iii"), (1, "a"), (1, "b"), (0, "iv"), (0, "v")]
    assert p.items[0].text == "the tenant has failed to pay rent within fifteen days: provided that he may pay on the first day;\u201d"
    assert GROUNDS[p.items[-1].start:p.items[-1].end].startswith("(v) the landlord")
    assert not p.holds(0, 20) and p.holds(p.items[1].start, p.items[1].end)


@pytest.mark.parametrize("text", [
    "1. Short title and extent.—\n(1) This Act may be called the X Act, 1939.\n(2) It extends to the whole of Pakistan.",
    "(2) The Controller shall decide.\n(3) An appeal lies to the District Judge.",
])
def test_sub_sections_under_a_heading_are_not_a_list(text):
    assert lists_in(text) == ()


def test_a_page_footnote_is_not_an_item_and_does_not_end_the_list():
    t = ("Where personal injury is caused to a workman—\n(a) by a defect in the works;\n(b) by negligence;\n"
         "(i) the Leased Area, see the Leased (Laws) Order, 1950 (G. G. O. 3 of 1950); and\n(c) by an order given to him;")
    assert [i.label for i in lists_in(t)[0].items] == ["a", "b", "c"]


def test_a_proviso_with_its_own_list_is_whole_and_belongs_to_the_end():
    t = ("The following goods are charged at zero per cent:--\n(a) goods exported;\n(b) stores for a ship;\n"
         "Provided that nothing in this section applies to goods which –\n(a) are smuggled; or\n(b) are banned.")
    (p,) = lists_in(t)
    assert [i.label for i in p.items] == ["a", "b"]
    assert p.tail == ("Provided that nothing in this section applies to goods which – (a) are smuggled; or (b) are banned.",)


def test_letters_run_past_h_into_i_and_do_not_become_roman():
    t = "The rules shall provide for the following—\n" + "\n".join(f"({c}) matter {c};" for c in "abcdefghij")
    assert [i.depth for i in lists_in(t)[0].items] == [0] * 10


def test_only_the_marks_of_print_leave_the_laws_words():
    assert clean("(2) It extends to the whole of 2[the Punjab], and applies to 1[****] all.") == \
        "(2) It extends to the whole of the Punjab, and applies to all."


@pytest.mark.parametrize("text,said", [
    ("(2) It extends to all the cantonments in Pakistan.", True),
    ("(2) It extends to the whole of Pakistan.", False),
    ("(2) It extends to the whole of the Punjab, except the cantonment areas.", True),
    ("(7) The provisions of this Ordinance shall apply to any advance tax due under this section.", False),
    ("(1) All premises other than those owned by Government, situated within an urban area, shall be subject to the "
     "provisions of this Ordinance: 1[****]", True),
])
def test_what_a_law_applies_to_is_a_line_that_limits_it(text, said):
    assert bool(LF.scope_lines(text)) is said


def test_an_exemption_that_opens_a_list_carries_the_whole_list():
    (line,) = LF.scope_lines("3. Nothing contained in this Act shall apply to—\n(a) evacuee property;\n(b) Government land.")
    assert line.endswith("(a) evacuee property; (b) Government land.")


def test_a_procedure_is_the_governing_bodys_own():
    t = "(1) The Controller shall issue a notice to the respondent to file written reply to the application within fifteen days."
    assert LF.procedure_score(t, True, 1, {"controller"}) is not None
    assert LF.procedure_score(t, True, 1, set()) is not None                       # "Grounds for eviction" names no body
    assert LF.procedure_score(t, True, 1, {"magistrate"}) is None
    assert LF.procedure_score("The Controller may order repairs.", True, 1, {"controller"}) is None


# ------------------------------------------------------------------------------------------------ in the reply

class _Live:
    def __init__(self, gone=()):
        self.gone = set(gone)

    def live_versions(self, packet, ids):
        return {i for i in ids if i not in self.gone}


def _item(base, key, label, text, role="reference", heading=None):
    return replace(base, key=key, unit_id=key, label=label, text=text, role=role, heading=heading,
                   version_ids=(f"v-{key}",), node_ids=(key,))


def _framed(territory="punjab"):
    p = _packet()
    out, _r = _verify(_d(), p)
    base = next(i for i in p.items if i.kind == "provision")
    cited = p.item(next(h for b in out.blocks for c in b.claims for h in c.citations))
    law = cited.label.rsplit(",", 1)[0]
    extra = (_item(base, "u-scope", f"{law}, s. 3", "(1) Nothing in this Act shall apply to a private bank."),
             _item(base, "u-proc", f"{law}, s. 19",
                   "(1) The Court shall issue a notice to the accused to file a written reply within fifteen days of the complaint."),
             _item(base, "u-other", "Cantonments Bribery Act, 1963, s. 17", "17. A person who bribes is punished.",
                   "governing", "Bribery in a cantonment"),
             _item(base, "u-other1", "Cantonments Bribery Act, 1963, s. 1", "(2) It extends to all the cantonments in Pakistan."))
    p2 = replace(p, territory=territory, items=p.items + extra, coverage={**(p.coverage or {}), "frame": {
        "applies": ["u-scope", "u-other1"], "procedure": ["u-proc"], "on_subject": ["u-other"]}})
    return out, p2


def test_the_frame_of_a_cited_law_reaches_the_reader_from_its_record():
    out, p = _framed()
    a = R.with_frame(out, p, _Live())
    rep = R.composed(a, p, R.frame_of(a, p))
    assert [(x.by, x.text) for x in rep.applies] == [("record", "(1) Nothing in this Act shall apply to a private bank.")]
    assert "within fifteen days" in rep.procedure[0].text and rep.procedure[0].by == "record"
    (o,) = rep.other_laws
    assert [t for _h, t in o.applies] == ["(2) It extends to all the cantonments in Pakistan."]
    shown = R.only_used(a, rep, out.citations)
    assert set(rep.handles()) <= set(shown.citations)                 # every part has a record to open
    assert rep.record()["shown"]["applies"] and rep.record()["shown"]["other_laws"]


def test_a_frame_unit_no_longer_law_is_not_shown():
    out, p = _framed()
    a = R.with_frame(out, p, _Live(gone={"v-u-proc", "v-u-other1"}))
    rep = R.composed(a, p, R.frame_of(a, p))
    assert rep.procedure == () and rep.other_laws == () and rep.applies
    assert hold([], p, _Live()) == {}


def test_a_law_of_another_place_is_not_offered():
    assert R._elsewhere("(2) It extends to the Federal Capital.", "sindh")
    assert not R._elsewhere("(2) It extends to the Karachi Division.", "sindh")
    assert not R._elsewhere("(2) It extends to all the cantonments in Pakistan.", "sindh")
    assert not R._elsewhere("(2) It extends to the Federal Capital.", None)


def test_a_packet_from_before_the_frame_is_unchanged():
    p = _packet()
    out, _r = _verify(_d(), p)
    assert R.frame_of(out, p) == () and R.other_laws_of(out, p) == () and R.with_frame(out, p, _Live()) is out


def test_a_claim_that_quotes_one_item_shows_the_whole_list():
    from nizam.generation.render import Quote
    p = _packet()
    out, _r = _verify(_d(), p)
    c = out.blocks[0].claims[0]
    h = c.citations[0]
    k = int(h[1:]) - 1
    items = list(p.items)
    items[k] = replace(items[k], text=GROUNDS)
    a = GROUNDS.index("the tenant has damaged")
    q = Quote(h, a, a + 22, GROUNDS[a:a + 22])
    out = replace(out, blocks=(replace(out.blocks[0], claims=(replace(c, quotes=(q,)),)),))
    (lst,) = R.lists_of(out, replace(p, items=tuple(items)))
    assert [lb for _d2, lb, _t in lst.items] == ["ii", "iii", "a", "b", "iv", "v"]


def test_a_question_about_a_law_the_answer_does_not_use_is_not_asked():
    out, p = _framed()
    other = next(h for h, i in zip(p.handles, p.items) if i.key == "u-other")
    mine = next(h for b in out.blocks for c in b.claims for h in c.citations)
    out = replace(out, missing_facts=(("F1", "Is it a hotel?", (other,)), ("F2", "Was it paid?", (mine,)), ("F3", "When?", ())))
    assert [f[0] for f in R._facts(out, p)] == ["F2", "F3"]


