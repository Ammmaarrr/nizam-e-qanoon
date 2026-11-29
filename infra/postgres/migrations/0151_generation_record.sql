-- 0151  The INV-3 record of a generation: what was asked, what the model read and wrote, and every check's verdict
--       (docs/05 §10, §9.2; docs/11 legal evidence integrity; DECISION-LOG D-194).
--
-- One run per non-anonymous request. Anonymous mode writes NOTHING here (docs/05 §10.1, docs/11): the recorder refuses
-- an anonymous request, and the anonymous container binds no recorder at all (L6).
--
--   prompt_artifact       the complete compiled prompt and schema, by their sha256 (a hash alone cannot rebuild one)
--   generation_run        the request, scope, retrieval decision, the packet (its handle map and texts), the outcome
--   provider_completion   the raw reply, verbatim: replay returns it, never regenerates (docs/05 §1.1)
--   answer_claim          each atomic claim as written, with its status after rendering and T1
--   answer_claim_evidence each support relation: handle, role, the node or paragraph, the pinned versions, the span
--   verification_result   every verdict, in order, per tier (render, T1, later T2/T3/T4)
--
-- Sensitive tier: generation_run.question, the packet's question and the prompt hold the user's words (docs/11
-- data classification). Row-level security is FORCED with no policy, so no role but a superuser reads or writes these
-- tables until L6 adds identity and its policies: deny by default. Rows are append-only: UPDATE is refused always;
-- DELETE only inside a transaction that sets nzq.erasure = 'approved' (the erasure procedure a deletion request runs).
--
-- No foreign key reaches the corpus: a stored answer must outlive a prune of retired revisions (D-024), and judgment
-- paragraphs are partitioned. The ids are kept as values, with the version ids and text digests that prove them.

CREATE TABLE prompt_artifact (
    sha256          char(64)    PRIMARY KEY CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    policy_version  text        NOT NULL,
    schema_version  text        NOT NULL,
    messages        jsonb       NOT NULL,
    json_schema     jsonb       NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE generation_run (
    id              uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id      text        NOT NULL UNIQUE,
    task            text        NOT NULL,
    language        text        NOT NULL CHECK (language IN ('en', 'ur')),
    reading_level   text        NOT NULL CHECK (reading_level IN ('plain', 'professional')),
    question        text        NOT NULL,
    as_of           date        NOT NULL,
    territory       text,
    jurisdictions   text[]      NOT NULL DEFAULT '{}',
    packet_digest   char(64)    NOT NULL,
    packet          jsonb       NOT NULL,
    retrieval       jsonb       NOT NULL,
    prompt_sha256   char(64)    NOT NULL REFERENCES prompt_artifact (sha256),
    model           text,
    outcome         text        NOT NULL CHECK (outcome IN ('draft', 'failure')),
    failure_code    text,
    failure_detail  text,
    pipeline        jsonb       NOT NULL,
    record_sha256   char(64)    NOT NULL CHECK (record_sha256 ~ '^[0-9a-f]{64}$'),
    created_at      timestamptz NOT NULL DEFAULT now(),
    CHECK ((outcome = 'failure') = (failure_code IS NOT NULL))
);
CREATE INDEX ix_generation_run_created ON generation_run (created_at);

CREATE TABLE provider_completion (
    run_id          uuid        PRIMARY KEY REFERENCES generation_run (id),
    text            text        NOT NULL,
    finish          text        NOT NULL,
    model           text        NOT NULL,
    usage           jsonb       NOT NULL DEFAULT '{}',
    sha256          char(64)    NOT NULL
);

CREATE TABLE answer_claim (
    run_id          uuid        NOT NULL REFERENCES generation_run (id),
    claim_id        text        NOT NULL,
    block_id        text        NOT NULL,
    block_kind      text        NOT NULL,
    ordinal         int         NOT NULL,
    text            text        NOT NULL,
    epistemic       text        NOT NULL,
    risk_tags       text[]      NOT NULL DEFAULT '{}',
    status          text        NOT NULL CHECK (status IN ('rendered', 'rejected')),
    reason          text,
    PRIMARY KEY (run_id, claim_id),
    CHECK ((status = 'rejected') = (reason IS NOT NULL))
);

CREATE TABLE answer_claim_evidence (
    run_id          uuid        NOT NULL,
    claim_id        text        NOT NULL,
    ordinal         int         NOT NULL,
    handle          text        NOT NULL CHECK (handle ~ '^E[1-9][0-9]*$'),
    role            text        NOT NULL,
    kind            text        NOT NULL CHECK (kind IN ('provision', 'judgment_paragraph')),
    node_id         uuid        NOT NULL,
    version_ids     uuid[]      NOT NULL DEFAULT '{}',
    span_start      int,
    span_end        int,
    PRIMARY KEY (run_id, claim_id, ordinal),
    FOREIGN KEY (run_id, claim_id) REFERENCES answer_claim (run_id, claim_id),
    CHECK ((span_start IS NULL) = (span_end IS NULL) AND (span_start IS NULL OR span_start < span_end))
);
CREATE INDEX ix_answer_claim_evidence_node ON answer_claim_evidence (node_id);

CREATE TABLE verification_result (
    run_id          uuid        NOT NULL REFERENCES generation_run (id),
    ordinal         int         NOT NULL,
    claim_id        text        NOT NULL,
    tier            text        NOT NULL,
    verdict         text        NOT NULL CHECK (verdict IN ('pass', 'reject')),
    reason          text,
    PRIMARY KEY (run_id, ordinal)
);

-- append-only (docs/11: the audit record is the challenge record)
CREATE FUNCTION generation_record_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' AND current_setting('nzq.erasure', true) = 'approved' THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION '% on % refused: the generation record is append-only (D-194)', TG_OP, TG_TABLE_NAME;
END $$;

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['prompt_artifact', 'generation_run', 'provider_completion', 'answer_claim',
                             'answer_claim_evidence', 'verification_result'] LOOP
        EXECUTE format('CREATE TRIGGER %I BEFORE UPDATE OR DELETE ON %I FOR EACH ROW
                        EXECUTE FUNCTION generation_record_append_only()', t || '_append_only', t);
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    END LOOP;
END $$;
