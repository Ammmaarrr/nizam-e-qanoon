"""L2: the INV-3 generation record (migration 0151; docs/05 §10; D-194). One transaction per run, append-only.

    write_run(record)         insert a run and everything under it, in one transaction; the prompt by its sha256
    read_run(request_id)      the stored run, as written (for replay and the report/challenge loop)

The record is assembled by L4 (nizam.generation.record), which refuses an anonymous request before it gets here.
"""
from __future__ import annotations

import json

from nizam.storage.db import connect


def write_run(rec: dict, connect_fn=connect) -> str:
    """rec: {prompt{sha256, policy_version, schema_version, messages, json_schema}, run{...}, completion{...}|None,
    claims[...], evidence[...], verdicts[...]} -> the run id"""
    p, r = rec["prompt"], rec["run"]
    with connect_fn() as conn, conn.cursor() as cur:
        cur.execute("""INSERT INTO prompt_artifact (sha256, policy_version, schema_version, messages, json_schema)
                       VALUES (%s, %s, %s, %s::jsonb, %s::jsonb) ON CONFLICT (sha256) DO NOTHING""",
                    (p["sha256"], p["policy_version"], p["schema_version"], json.dumps(p["messages"]),
                     json.dumps(p["json_schema"])))
        cur.execute("""INSERT INTO generation_run (request_id, task, language, reading_level, question, as_of, territory,
                              jurisdictions, packet_digest, packet, retrieval, prompt_sha256, model, outcome,
                              failure_code, failure_detail, pipeline, record_sha256)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s, %s, %s, %s, %s::jsonb, %s)
                       RETURNING id::text""",
                    (r["request_id"], r["task"], r["language"], r["reading_level"], r["question"], r["as_of"],
                     r["territory"], r["jurisdictions"], r["packet_digest"], json.dumps(r["packet"]),
                     json.dumps(r["retrieval"], default=str), p["sha256"], r["model"], r["outcome"],
                     r["failure_code"], r["failure_detail"], json.dumps(r["pipeline"]), r["record_sha256"]))
        run_id = cur.fetchone()[0]
        c = rec.get("completion")
        if c:
            cur.execute("""INSERT INTO provider_completion (run_id, text, finish, model, usage, sha256)
                           VALUES (%s, %s, %s, %s, %s::jsonb, %s)""",
                        (run_id, c["text"], c["finish"], c["model"], json.dumps(c["usage"]), c["sha256"]))
        for cl in rec.get("claims", []):
            cur.execute("""INSERT INTO answer_claim (run_id, claim_id, block_id, block_kind, ordinal, text, epistemic,
                                  risk_tags, status, reason) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                        (run_id, cl["claim_id"], cl["block_id"], cl["block_kind"], cl["ordinal"], cl["text"],
                         cl["epistemic"], cl["risk_tags"], cl["status"], cl["reason"]))
        for e in rec.get("evidence", []):
            cur.execute("""INSERT INTO answer_claim_evidence (run_id, claim_id, ordinal, handle, role, kind, node_id,
                                  version_ids, span_start, span_end)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s::uuid[], %s, %s)""",
                        (run_id, e["claim_id"], e["ordinal"], e["handle"], e["role"], e["kind"], e["node_id"],
                         e["version_ids"], e["span_start"], e["span_end"]))
        for i, v in enumerate(rec.get("verdicts", []), 1):
            cur.execute("""INSERT INTO verification_result (run_id, ordinal, claim_id, tier, verdict, reason)
                           VALUES (%s, %s, %s, %s, %s, %s)""", (run_id, i, v[0], v[1], v[2], v[3]))
        conn.commit()
    return run_id


def read_run(request_id: str, connect_fn=connect) -> dict | None:
    with connect_fn() as conn, conn.cursor() as cur:
        cur.execute("""SELECT r.id::text, r.request_id, r.task, r.language, r.reading_level, r.question, r.as_of,
                              r.territory, r.jurisdictions, r.packet_digest, r.packet, r.retrieval, r.prompt_sha256,
                              r.model, r.outcome, r.failure_code, r.failure_detail, r.pipeline, r.record_sha256,
                              p.messages, p.json_schema, p.policy_version, p.schema_version
                         FROM generation_run r JOIN prompt_artifact p ON p.sha256 = r.prompt_sha256
                        WHERE r.request_id = %s""", (request_id,))
        row = cur.fetchone()
        if row is None:
            return None
        cols = [d.name for d in cur.description]
        run = dict(zip(cols, row))
        cur.execute("SELECT text, finish, model, usage, sha256 FROM provider_completion WHERE run_id = %s",
                    (run["id"],))
        c = cur.fetchone()
        run["completion"] = dict(text=c[0], finish=c[1], model=c[2], usage=c[3], sha256=c[4]) if c else None
        cur.execute("""SELECT claim_id, block_id, block_kind, ordinal, text, epistemic, risk_tags, status, reason
                         FROM answer_claim WHERE run_id = %s ORDER BY ordinal""", (run["id"],))
        run["claims"] = [dict(zip([d.name for d in cur.description], x)) for x in cur.fetchall()]
        cur.execute("""SELECT claim_id, ordinal, handle, role, kind, node_id::text, version_ids::text[], span_start,
                              span_end FROM answer_claim_evidence WHERE run_id = %s ORDER BY claim_id, ordinal""",
                    (run["id"],))
        run["evidence"] = [dict(zip([d.name for d in cur.description], x)) for x in cur.fetchall()]
        cur.execute("""SELECT claim_id, tier, verdict, reason FROM verification_result WHERE run_id = %s
                        ORDER BY ordinal""", (run["id"],))
        run["verdicts"] = [tuple(x) for x in cur.fetchall()]
        conn.rollback()
    return run
