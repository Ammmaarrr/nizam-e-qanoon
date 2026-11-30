"""G0 against the corpus (D-190): a packet built from a real retrieve() names only operative units, a scripted reply
citing its handles becomes a Draft, a handle one past the packet is refused, and judgment items come only from a
context the precedent gate passed. Invented questions only; asserts rules, never today's counts."""
from __future__ import annotations

import json
from datetime import date

import pytest

from nizam.generation.contracts import Draft, GenerationFailure, GenerationRequest
from nizam.generation.draft import propose
from nizam.generation.packet import from_grounding
from nizam.generation.providers.fake import ScriptedProvider
from nizam.retrieval import gate as G
from nizam.storage.lexical import Filters

AS_OF = date(2026, 11, 29)
F = Filters(as_of=AS_OF, jurisdictions=("fed",))


@pytest.fixture(scope="module")
def law(request):
    try:
        from nizam.storage.db import connect
        with connect() as c, c.cursor() as cur:
            cur.execute("SELECT count(*) FROM chunk LIMIT 1")
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"corpus not reachable: {type(exc).__name__}")
    mp = pytest.MonkeyPatch()
    mp.setenv("NIZAM_DENSE_PROFILE", "cpu")
    mp.setenv("NIZAM_RERANK_PROFILE", "cpu")
    request.addfinalizer(mp.undo)
    out = G.retrieve("What is the punishment for qatl-i-amd?", F)
    if not isinstance(out, G.GroundingContext):
        pytest.skip(f"the question did not pass the gate here: {out.code}")
    return out, connect


def _first_words(text, n=6):
    """the item's first n words, as a model would copy them (D-202: quote first)"""
    return " ".join(text.split()[:n])


def _reply(n, quote="these words are not in the item"):
    return {"blocks": [{"block_id": "B1", "kind": "rule", "claims": [
        {"claim_id": "C1", "support": [{"handle": f"E{n}", "role": "primary", "quote": quote}],
         "text": "The provision sets out the punishment for qatl-i-amd.", "epistemic": "source_stated",
         "risk_tags": ["liberty"]}]}]}


def test_a_packet_from_a_real_context_names_only_operative_units_and_answers_through_its_handles(law):
    ctx, connect = law
    p = from_grounding(ctx)
    assert p.handles == tuple(f"E{i}" for i in range(1, len(p.items) + 1))
    assert all(it.kind == "provision" and it.text and it.label for it in p.items)
    versions = sorted({v for it in p.items for v in it.version_ids})
    with connect() as c, c.cursor() as cur:                     # INV-5: every version read is operative at as_of
        cur.execute("SELECT set_config('nzq.as_of', %s, true), set_config('nzq.territory', %s, true)",
                    (AS_OF.isoformat(), ""))
        cur.execute("SELECT count(DISTINCT version_id) FROM operative_provision WHERE version_id = ANY(%s::uuid[])",
                    (versions,))
        assert cur.fetchone()[0] == len(versions)
    req = GenerationRequest(request_id="db1", task="legal_answer", packet=p)
    ok = propose(req, ScriptedProvider(json.dumps(_reply(1, _first_words(p.item("E1").text)))))
    assert isinstance(ok, Draft) and ok.packet_digest == p.digest()
    forged = propose(req, ScriptedProvider(json.dumps(_reply(len(p.items) + 1))))
    assert isinstance(forged, GenerationFailure) and forged.code == "SCHEMA_INVALID"
    # D-202: words the law does not hold are an invented quotation, and the whole reply is refused
    invented = propose(req, ScriptedProvider(json.dumps(_reply(1, "whoever commits qatl shall be hanged"))))
    assert isinstance(invented, GenerationFailure) and invented.code == "SUPPORT_INVALID"
    assert "not in E1" in invented.detail


def test_the_renderer_cites_from_records_and_quotes_the_laws_own_words(law):
    """G1a (D-192): every citation rendered from records; every quotation is the law's own words, proved against the
    node texts re-read through operative_provision, independently of the packet"""
    import re
    from nizam.generation.render import DatabaseReader, render
    from nizam.storage import evidence_read
    ctx, connect = law
    p = from_grounding(ctx)
    it = p.item("E1")
    reply = _reply(1, _first_words(it.text))                               # the first six words, quoted
    draft = propose(GenerationRequest(request_id="db2", task="legal_answer", packet=p),
                    ScriptedProvider(json.dumps(reply)))
    assert isinstance(draft, Draft), draft
    r = render(draft, p, DatabaseReader())
    assert not r.defects and r.claims[0].status == "rendered", (r.defects, r.claims)
    cit = r.citations["E1"]
    assert cit.label == it.label and cit.version_ids == it.version_ids and cit.as_of == AS_OF
    (q,) = r.claims[0].quotes
    with evidence_read.session(F) as s:
        nodes = s.nodes_of(list(it.node_ids))
    # a node prints its heading (a defined term, a marginal note) before its words: both are the law's print
    law_words = " ".join(" ".join(" ".join(x for x in (n.heading, n.text) if x).split()) for n in nodes.values())
    assert {n.version_id for n in nodes.values()} == set(it.version_ids)          # INV-5: same versions, now
    # the quotation, with the line labels assembly prints removed, is a run of the law's own words
    quoted = " ".join(w for w in q.text.split() if not re.fullmatch(r"\(?[0-9A-Za-z]{1,4}\)|[0-9]+[A-Z]?\.", w))
    assert quoted and quoted in law_words, (quoted, law_words[:300])


def test_a_real_run_is_recorded_and_replays_exactly_against_the_database(law):
    """G1's exit gate on real data (D-194): a retrieved packet, rendered and T1-checked against the live database,
    recorded, read back and replayed from its stored reply to the same claims and verdicts"""
    import uuid
    from nizam.generation import t1
    from nizam.generation.record import record, replay, retrieval_of
    from nizam.generation.render import DatabaseReader, render
    from test_generation_g1_record import _erase
    ctx, connect = law
    p = from_grounding(ctx)
    rid = f"test-{uuid.uuid4()}"
    req = GenerationRequest(request_id=rid, task="legal_answer", packet=p)
    draft = propose(req, ScriptedProvider(json.dumps(_reply(1, _first_words(p.item("E1").text)))))
    rendered = t1.apply(render(draft, p, DatabaseReader()), p)
    try:
        record(req, draft, rendered, retrieval_of(ctx))
        again = replay(rid)
        assert again.exact, again.mismatches
        assert [c.status for c in again.rendered.claims] == [c.status for c in rendered.claims]
    finally:
        _erase(connect, rid)


def test_a_passing_context_with_many_short_definitions_still_becomes_a_packet(law):
    """D-209: assembly caps whole units at 20 but definitions only by its character budget; a passing context of 72
    items (56 definitions) was refused by the old ceiling of 60. Asserts the rule: whatever passes becomes a packet."""
    out = G.retrieve("What does the law say about facilities for making complaints?", F)
    if not isinstance(out, G.GroundingContext):
        pytest.skip(f"the question did not pass the gate here: {out.code}")
    p = from_grounding(out)
    assert len(p.items) == len(out.evidence) and p.handles[-1] == f"E{len(out.evidence)}"


def test_an_ungated_precedent_context_is_discovery_never_evidence(law):
    # the positive path is a pure function, proved in test_generation_g0.py with a gated context: the CPU precedent
    # gate passes about a third of answerable dev cases (D-174), so a live pass cannot be relied on here
    from nizam.domain.precedent import PrecedentContext, context_for, seed_from
    from nizam.domain.precedent.packet import packet_items
    from nizam.storage.authority import Subordinate
    ctx, _ = law
    ungated = context_for("What is the punishment for qatl-i-amd under the Penal Code?", as_of=AS_OF,
                          forum=Subordinate("punjab"), gate=False, **seed_from(ctx))
    assert isinstance(ungated, PrecedentContext) and not ungated.gated and ungated.items
    with pytest.raises(ValueError):
        packet_items(ungated)                                   # INV-2: only a gated context may be cited
