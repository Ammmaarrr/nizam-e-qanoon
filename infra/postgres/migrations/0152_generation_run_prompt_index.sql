-- 0152  Index generation_run's foreign key to prompt_artifact (DECISION-LOG D-194).
--
-- Erasing a prompt artifact checks every run that may reference it; without an index that is a scan per row, the
-- cost D-183 measured on the judgment prune (unindexed foreign-key children made deletes take hours, 0149). The other
-- foreign keys of 0151 are covered by their tables' primary keys.

CREATE INDEX IF NOT EXISTS ix_generation_run_prompt ON generation_run (prompt_sha256);
