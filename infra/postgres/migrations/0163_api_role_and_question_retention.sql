-- 0163  The API's own database login, and saved questions deleted after 30 days (DECISION-LOG D-427, D-428; docs/11).
--
-- 1. nizam_api. The API logged in as `nizam`, the superuser that owns every table, so the row-level security FORCED on
--    the generation record (0151) and the judge's labels (0158) never applied to it, and a fault in one route could
--    have changed the law. nizam_api can read the corpus and add a record; it cannot change or delete a row of the law,
--    alter a table, or read the job queue. docs/11: "The application role has no write grant on corpus tables at all."
--    The role is made here without a login; infra/scripts/api-role.sh gives it a password from infra/.env, so no secret
--    is in git. A role belongs to the cluster, not the database: CREATE is skipped when it exists.
-- 2. erase_old_questions(days). An answer's INV-3 record holds the reader's own words (question, packet, prompt). The
--    owner's ruling of 28 Dec 2026: delete them after 30 days. The function is the only way to delete a record: it
--    refuses fewer than 30 days, touches only task 'legal_answer' (a judgment summary holds no reader's words), and
--    writes a count of what it erased. INV-3 then holds for 30 days, not for ever; docs/11 says so.
--
-- REVERSAL: DROP FUNCTION erase_old_questions; DROP TABLE question_erasure; DROP OWNED BY nizam_api; DROP ROLE nizam_api.

BEGIN;
SET LOCAL lock_timeout = '10s';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nizam_api') THEN
        CREATE ROLE nizam_api NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
END $$;

GRANT USAGE ON SCHEMA public TO nizam_api;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO nizam_api;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO nizam_api;
REVOKE ALL ON job FROM nizam_api;
DO $$                                                   -- BM25 search (pg_search) lives in its own schemas
DECLARE s text;
BEGIN
    FOREACH s IN ARRAY ARRAY['paradedb', 'pdb'] LOOP
        IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = s) THEN
            EXECUTE format('GRANT USAGE ON SCHEMA %I TO nizam_api', s);
            EXECUTE format('GRANT SELECT ON ALL TABLES IN SCHEMA %I TO nizam_api', s);
        END IF;
    END LOOP;
END $$;

-- what an answer writes: its record, and the judge's labels. Read back and added to; never changed or deleted.
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['prompt_artifact', 'generation_run', 'provider_completion', 'answer_claim',
                             'answer_claim_evidence', 'verification_result', 'situation_label'] LOOP
        EXECUTE format('GRANT SELECT, INSERT ON %I TO nizam_api', t);
        EXECUTE format('CREATE POLICY api_reads ON %I FOR SELECT TO nizam_api USING (true)', t);
        EXECUTE format('CREATE POLICY api_adds ON %I FOR INSERT TO nizam_api WITH CHECK (true)', t);
    END LOOP;
END $$;

CREATE TABLE question_erasure (
    id          bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    erased_at   timestamptz NOT NULL DEFAULT now(),
    cutoff      timestamptz NOT NULL,
    runs        int         NOT NULL CHECK (runs >= 0),
    prompts     int         NOT NULL CHECK (prompts >= 0)
);
COMMENT ON TABLE question_erasure IS
    'D-427: how many saved questions each run of erase_old_questions deleted, and the date before which; no words';

CREATE FUNCTION erase_old_questions(p_days int DEFAULT 30) RETURNS TABLE (runs int, prompts int)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    cut timestamptz := now() - make_interval(days => p_days);
    old uuid[];
    n_runs int := 0;
    n_prompts int := 0;
BEGIN
    IF p_days IS NULL OR p_days < 30 THEN
        RAISE EXCEPTION 'erase_old_questions(%): records are kept for at least 30 days (D-427)', p_days;
    END IF;
    PERFORM set_config('nzq.erasure', 'approved', true);
    SELECT coalesce(array_agg(g.id), '{}') INTO old FROM generation_run g
     WHERE g.task = 'legal_answer' AND g.created_at < cut;
    DELETE FROM verification_result   WHERE run_id = ANY(old);
    DELETE FROM answer_claim_evidence WHERE run_id = ANY(old);
    DELETE FROM answer_claim          WHERE run_id = ANY(old);
    DELETE FROM provider_completion   WHERE run_id = ANY(old);
    DELETE FROM generation_run        WHERE id = ANY(old);
    GET DIAGNOSTICS n_runs = ROW_COUNT;
    DELETE FROM prompt_artifact p
     WHERE p.created_at < cut AND NOT EXISTS (SELECT 1 FROM generation_run g WHERE g.prompt_sha256 = p.sha256);
    GET DIAGNOSTICS n_prompts = ROW_COUNT;
    PERFORM set_config('nzq.erasure', '', true);
    IF n_runs > 0 OR n_prompts > 0 THEN
        INSERT INTO question_erasure (cutoff, runs, prompts) VALUES (cut, n_runs, n_prompts);
    END IF;
    RETURN QUERY SELECT n_runs, n_prompts;
END $$;
REVOKE ALL ON FUNCTION erase_old_questions(int) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION erase_old_questions(int) TO nizam_api;

COMMIT;
