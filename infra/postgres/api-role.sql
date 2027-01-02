-- What the API's login may do (D-428). Migration 0163 made these grants once; this file makes them again, any number of
-- times, because a dump is taken and restored without its grants (--no-acl). Run by infra/scripts/api-role.sh, which
-- `./nz up` and both restore scripts call. Policies and the function itself are in the dump.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nizam_api') THEN
        CREATE ROLE nizam_api NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
END $$;
DO $$
DECLARE s text; t text;
BEGIN
    IF to_regclass('question_erasure') IS NULL THEN
        RAISE NOTICE 'api-role: this database is older than migration 0163; run the migrations first';
        RETURN;
    END IF;
    GRANT USAGE ON SCHEMA public TO nizam_api;
    GRANT SELECT ON ALL TABLES IN SCHEMA public TO nizam_api;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO nizam_api;
    REVOKE ALL ON job FROM nizam_api;
    FOREACH s IN ARRAY ARRAY['paradedb', 'pdb'] LOOP
        IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = s) THEN
            EXECUTE format('GRANT USAGE ON SCHEMA %I TO nizam_api', s);
            EXECUTE format('GRANT SELECT ON ALL TABLES IN SCHEMA %I TO nizam_api', s);
        END IF;
    END LOOP;
    FOREACH t IN ARRAY ARRAY['prompt_artifact', 'generation_run', 'provider_completion', 'answer_claim',
                             'answer_claim_evidence', 'verification_result', 'situation_label'] LOOP
        EXECUTE format('GRANT INSERT ON %I TO nizam_api', t);
    END LOOP;
    REVOKE ALL ON FUNCTION erase_old_questions(int) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION erase_old_questions(int) TO nizam_api;
END $$;
