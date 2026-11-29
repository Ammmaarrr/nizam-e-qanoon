"""G1c (docs/05 §1.1, §10; D-194): the INV-3 record. Anonymous requests are never recorded; a record is sealed by its
digest; a stored run replays to the same claims and verdicts from its stored reply; the rows are append-only."""
from __future__ import annotations

import json
import uuid
from dataclasses import replace
from datetime import date

import pytest

from nizam.generation import t1
from nizam.generation.contracts import Draft, GenerationRequest
from nizam.generation.draft import propose
from nizam.generation.packet import from_record, to_record
from nizam.generation.providers.fake import ScriptedProvider
from nizam.generation.record import build
from nizam.generation.render import render

from test_generation_g0 import _packet, _reply
from test_generation_g1_render import FakeReader

RETRIEVAL = {"gate": {"decision": "pass", "calibration": "test"}, "bundle": []}


def _uuid_packet():
    """the hand-built packet with corpus-shaped ids (node and version ids are uuids in the store)"""
    p = _packet()
    u = lambda s: str(uuid.uuid5(uuid.NAMESPACE_URL, s))                  # noqa: E731 -- stable across runs
    items = tuple(replace(i, key=u(i.key), version_ids=tuple(u(v) for v in i.version_ids),
                          node_ids=tuple(u(i.key) for _ in i.version_ids)) for i in p.items)
    return replace(p, items=items)


def _req(anonymous=False, rid="r1"):
    return GenerationRequest(request_id=rid, task="legal_answer", packet=_uuid_packet(), anonymous=anonymous)


def _reader(live=None):
    from test_generation_g0 import PARA
    para = _uuid_packet().items[2].key
    return FakeReader(live=live, paragraphs={para: {"text": PARA, "source_url": "https://court.example/j1.pdf"}})


def _outcome(req):
    out = propose(req, ScriptedProvider(json.dumps(_reply())))
    assert isinstance(out, Draft)
    return out, t1.apply(render(out, req.packet, _reader()), req.packet)


def test_an_anonymous_request_is_never_recorded():
    req = _req(anonymous=True)
    out, rendered = _outcome(req)
    with pytest.raises(PermissionError):
        build(req, out, rendered, RETRIEVAL)


def test_a_record_holds_every_claim_relation_and_verdict_and_is_sealed():
    req = _req()
    out, rendered = _outcome(req)
    rec = build(req, out, rendered, RETRIEVAL)
    assert rec["prompt"]["sha256"] == out.prompt_sha256 and rec["run"]["packet_digest"] == req.packet.digest()
    assert [c["claim_id"] for c in rec["claims"]] == ["C1", "C2", "C3"]
    assert {(e["claim_id"], e["handle"]) for e in rec["evidence"]} == {("C1", "E1"), ("C1", "E2"), ("C2", "E1"),
                                                                        ("C3", "E3")}
    assert len(rec["verdicts"]) == len(rendered.verdicts) and rec["completion"]["text"] == out.completion.text
    again = build(req, out, rendered, RETRIEVAL)
    assert again["run"]["record_sha256"] == rec["run"]["record_sha256"]              # deterministic seal
    other = build(req, out, rendered, {**RETRIEVAL, "gate": {"decision": "pass", "calibration": "other"}})
    assert other["run"]["record_sha256"] != rec["run"]["record_sha256"]              # any change breaks it


def test_a_stored_packet_keeps_its_digest():
    p = replace(_packet(), coverage={"as_of": date(2026, 11, 29), "skipped": ("a", "b")})
    assert from_record(json.loads(json.dumps(to_record(p)))).digest() == p.digest()


# ------------------------------------------------------------------------------------------------ against the database

@pytest.fixture(scope="module")
def db():
    try:
        from nizam.storage.db import connect
        with connect() as c, c.cursor() as cur:
            cur.execute("SELECT count(*) FROM generation_run")
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"generation record not reachable: {type(exc).__name__}")
    return connect


def _erase(connect, request_id):
    with connect() as c, c.cursor() as cur:
        cur.execute("SET LOCAL nzq.erasure = 'approved'")
        cur.execute("SELECT id, prompt_sha256 FROM generation_run WHERE request_id = %s", (request_id,))
        row = cur.fetchone()
        if row:
            rid, sha = row
            for t in ("verification_result", "answer_claim_evidence", "answer_claim", "provider_completion"):
                cur.execute(f"DELETE FROM {t} WHERE run_id = %s", (rid,))
            cur.execute("DELETE FROM generation_run WHERE id = %s", (rid,))
            cur.execute("""DELETE FROM prompt_artifact p WHERE sha256 = %s
                             AND NOT EXISTS (SELECT 1 FROM generation_run r WHERE r.prompt_sha256 = p.sha256)""", (sha,))
        c.commit()


def test_a_recorded_run_replays_exactly_from_its_stored_reply(db):
    from nizam.generation.record import record, replay
    from nizam.storage.generation_record import read_run
    rid = f"test-{uuid.uuid4()}"
    req = _req(rid=rid)
    out, rendered = _outcome(req)
    try:
        record(req, out, rendered, RETRIEVAL)
        stored = read_run(rid)
        assert stored["outcome"] == "draft" and stored["question"] == req.packet.question
        assert [c["status"] for c in stored["claims"]] == [c.status for c in rendered.claims]
        r = replay(rid, reader=_reader())
        assert r.exact, r.mismatches
        assert isinstance(r.outcome, Draft) and r.outcome.completion.text == out.completion.text
        # a replay whose reads differ from the record is reported, field by field
        drift = replay(rid, reader=_reader(live=set()))
        assert not drift.exact and {m[0] for m in drift.mismatches} >= {"claims", "verdicts"}
    finally:
        _erase(db, rid)
    assert read_run(rid) is None


def test_the_record_is_append_only_and_erasure_needs_its_setting(db):
    from nizam.generation.record import record
    rid = f"test-{uuid.uuid4()}"
    req = _req(rid=rid)
    out, rendered = _outcome(req)
    record(req, out, rendered, RETRIEVAL)
    try:
        with db() as c, c.cursor() as cur:
            with pytest.raises(Exception, match="append-only"):
                cur.execute("UPDATE generation_run SET question = 'x' WHERE request_id = %s", (rid,))
        with db() as c, c.cursor() as cur:
            with pytest.raises(Exception, match="append-only"):
                cur.execute("DELETE FROM answer_claim WHERE run_id = (SELECT id FROM generation_run "
                            "WHERE request_id = %s)", (rid,))
        with db() as c, c.cursor() as cur:
            cur.execute("""SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class
                            WHERE relname IN ('generation_run', 'provider_completion', 'answer_claim')""")
            assert all(r[1] and r[2] for r in cur.fetchall())                      # RLS forced: deny by default
    finally:
        _erase(db, rid)
