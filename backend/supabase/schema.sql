-- ============================================================
-- Nizam-e-Qanoon — Supabase PostgreSQL Schema
-- ============================================================
-- Run this in Supabase SQL Editor to set up the database.
-- Includes Row-Level Security (RLS) policies.
--
-- FIXED: Removed all invalid PostgreSQL syntax:
--   ✗  CREATE TYPE IF NOT EXISTS  (not supported in PostgreSQL)
--   ✗  CREATE TRIGGER IF NOT EXISTS  (not supported in PostgreSQL)
--   ✓  Use DO $$ ... EXCEPTION WHEN duplicate_object ... $$ for types
--   ✓  Use DROP TRIGGER IF EXISTS + CREATE TRIGGER for triggers
-- ============================================================

-- ── Extensions ────────────────────────────────────────────────────────────────
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- ── Users ─────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id                 BIGSERIAL PRIMARY KEY,
    email              VARCHAR(255) UNIQUE NOT NULL,
    hashed_password    VARCHAR(255) NOT NULL,
    full_name          VARCHAR(255),
    is_active          BOOLEAN DEFAULT TRUE,
    is_admin           BOOLEAN DEFAULT FALSE,
    preferred_language VARCHAR(10) DEFAULT 'en',
    created_at         TIMESTAMPTZ DEFAULT NOW(),
    updated_at         TIMESTAMPTZ DEFAULT NOW()
);

-- ── Statutes ───────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS statutes (
    id              BIGSERIAL PRIMARY KEY,
    title           VARCHAR(500) NOT NULL,
    short_title     VARCHAR(200),
    statute_number  VARCHAR(100),
    enactment_year  INTEGER,
    enactment_date  DATE,
    category        VARCHAR(100) NOT NULL DEFAULT 'General',
    full_text       TEXT NOT NULL,
    language        VARCHAR(10) DEFAULT 'en',
    source_url      VARCHAR(500),
    is_active       BOOLEAN DEFAULT TRUE,
    last_amended    DATE,
    amendment_notes TEXT,
    vector_indexed  BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_statutes_category  ON statutes(category);
CREATE INDEX IF NOT EXISTS idx_statutes_year      ON statutes(enactment_year);
CREATE INDEX IF NOT EXISTS idx_statutes_title_trgm
    ON statutes USING GIN (title gin_trgm_ops);

-- ── Judgments ──────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS judgments (
    id                   BIGSERIAL PRIMARY KEY,
    citation             VARCHAR(200) UNIQUE NOT NULL,
    citation_series      VARCHAR(20)  NOT NULL,   -- PLD | SCMR | YLR | MLD | CLC
    court                VARCHAR(100) NOT NULL,
    year                 INTEGER      NOT NULL,
    page_number          INTEGER,
    case_title           VARCHAR(500),
    decision_date        DATE,
    bench                TEXT,
    facts                TEXT,
    arguments_plaintiff  TEXT,
    arguments_defendant  TEXT,
    legal_reasoning      TEXT,
    verdict              TEXT,
    full_text            TEXT         NOT NULL,
    summary              TEXT,
    summary_generated    BOOLEAN DEFAULT FALSE,
    source_url           VARCHAR(500),
    vector_indexed       BOOLEAN DEFAULT FALSE,
    created_at           TIMESTAMPTZ DEFAULT NOW(),
    updated_at           TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_judgments_year    ON judgments(year);
CREATE INDEX IF NOT EXISTS idx_judgments_court   ON judgments(court);
CREATE INDEX IF NOT EXISTS idx_judgments_series  ON judgments(citation_series);
CREATE INDEX IF NOT EXISTS idx_judgments_citation_trgm
    ON judgments USING GIN (citation gin_trgm_ops);

-- ── Citation Type ENUM ─────────────────────────────────────────────────────────
-- PostgreSQL does NOT support  CREATE TYPE IF NOT EXISTS
-- Use a DO block with EXCEPTION to safely create the type only if it doesn't exist.
DO $$
BEGIN
    CREATE TYPE citation_type_enum AS ENUM (
        'interprets', 'applies', 'overrules', 'distinguishes', 'follows', 'approved'
    );
EXCEPTION
    WHEN duplicate_object THEN
        RAISE NOTICE 'Type citation_type_enum already exists, skipping.';
END;
$$;

-- ── Citation Graph — Statute ↔ Judgment edges ──────────────────────────────────
CREATE TABLE IF NOT EXISTS statute_judgment_citations (
    id                BIGSERIAL PRIMARY KEY,
    judgment_id       BIGINT REFERENCES judgments(id) ON DELETE CASCADE,
    statute_id        BIGINT REFERENCES statutes(id)  ON DELETE CASCADE,
    citation_type     citation_type_enum NOT NULL DEFAULT 'applies',
    section_reference VARCHAR(200),
    created_at        TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(judgment_id, statute_id, citation_type)
);

CREATE INDEX IF NOT EXISTS idx_sjc_judgment ON statute_judgment_citations(judgment_id);
CREATE INDEX IF NOT EXISTS idx_sjc_statute  ON statute_judgment_citations(statute_id);

-- ── Citation Graph — Judgment ↔ Judgment edges ────────────────────────────────
CREATE TABLE IF NOT EXISTS judgment_judgment_citations (
    id                 BIGSERIAL PRIMARY KEY,
    citing_judgment_id BIGINT REFERENCES judgments(id) ON DELETE CASCADE,
    cited_judgment_id  BIGINT REFERENCES judgments(id) ON DELETE CASCADE,
    citation_type      citation_type_enum NOT NULL DEFAULT 'follows',
    created_at         TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(citing_judgment_id, cited_judgment_id)
);

-- ── Procedural Guides ──────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS procedural_guides (
    id                     BIGSERIAL PRIMARY KEY,
    action_type            VARCHAR(200) UNIQUE NOT NULL,
    title_en               VARCHAR(300) NOT NULL,
    title_ur               VARCHAR(300),
    description_en         TEXT,
    description_ur         TEXT,
    steps                  JSONB NOT NULL DEFAULT '[]',
    official_portals       JSONB NOT NULL DEFAULT '[]',
    applicable_statute_ids JSONB NOT NULL DEFAULT '[]',
    category               VARCHAR(100) NOT NULL DEFAULT 'General',
    vector_indexed         BOOLEAN DEFAULT FALSE,
    created_at             TIMESTAMPTZ DEFAULT NOW(),
    updated_at             TIMESTAMPTZ DEFAULT NOW()
);

-- ── Document Templates ─────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS document_templates (
    id                  BIGSERIAL PRIMARY KEY,
    document_type       VARCHAR(100) UNIQUE NOT NULL,
    title_en            VARCHAR(300) NOT NULL,
    title_ur            VARCHAR(300),
    description         TEXT,
    latex_template      TEXT NOT NULL DEFAULT '',
    variables           JSONB NOT NULL DEFAULT '[]',
    interview_questions JSONB NOT NULL DEFAULT '[]',
    applicable_law      VARCHAR(300),
    stamp_duty_note     TEXT,
    is_active           BOOLEAN DEFAULT TRUE,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ── updated_at trigger function ────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ── Create triggers for each table ────────────────────────────────────────────
-- PostgreSQL does NOT support  CREATE TRIGGER IF NOT EXISTS
-- Use  DROP TRIGGER IF EXISTS  then  CREATE TRIGGER  instead.

DROP TRIGGER IF EXISTS update_users_updated_at             ON users;
CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_statutes_updated_at          ON statutes;
CREATE TRIGGER update_statutes_updated_at
    BEFORE UPDATE ON statutes
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_judgments_updated_at         ON judgments;
CREATE TRIGGER update_judgments_updated_at
    BEFORE UPDATE ON judgments
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_procedural_guides_updated_at ON procedural_guides;
CREATE TRIGGER update_procedural_guides_updated_at
    BEFORE UPDATE ON procedural_guides
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_document_templates_updated_at ON document_templates;
CREATE TRIGGER update_document_templates_updated_at
    BEFORE UPDATE ON document_templates
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================================
-- Row-Level Security (RLS) Policies
-- ============================================================

ALTER TABLE users             ENABLE ROW LEVEL SECURITY;
ALTER TABLE statutes          ENABLE ROW LEVEL SECURITY;
ALTER TABLE judgments         ENABLE ROW LEVEL SECURITY;
ALTER TABLE procedural_guides ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_templates ENABLE ROW LEVEL SECURITY;

-- Drop policies first so re-running this script is safe
DROP POLICY IF EXISTS "statutes_read_public"    ON statutes;
DROP POLICY IF EXISTS "statutes_write_admin"    ON statutes;
DROP POLICY IF EXISTS "judgments_read_public"   ON judgments;
DROP POLICY IF EXISTS "judgments_write_admin"   ON judgments;
DROP POLICY IF EXISTS "procedures_read_public"  ON procedural_guides;
DROP POLICY IF EXISTS "templates_read_public"   ON document_templates;
DROP POLICY IF EXISTS "users_read_own"          ON users;
DROP POLICY IF EXISTS "users_update_own"        ON users;

-- Statutes: publicly readable, admin-only writes
CREATE POLICY "statutes_read_public"  ON statutes FOR SELECT USING (true);
CREATE POLICY "statutes_write_admin"  ON statutes FOR ALL
    USING ((auth.jwt() ->> 'is_admin')::BOOLEAN = true);

-- Judgments: publicly readable, admin-only writes
CREATE POLICY "judgments_read_public" ON judgments FOR SELECT USING (true);
CREATE POLICY "judgments_write_admin" ON judgments FOR ALL
    USING ((auth.jwt() ->> 'is_admin')::BOOLEAN = true);

-- Procedural guides: publicly readable
CREATE POLICY "procedures_read_public" ON procedural_guides FOR SELECT USING (true);

-- Document templates: publicly readable
CREATE POLICY "templates_read_public"  ON document_templates FOR SELECT USING (true);

-- Users: each user can only see/update their own row
CREATE POLICY "users_read_own"   ON users FOR SELECT
    USING (id::TEXT = (auth.jwt() ->> 'sub'));
CREATE POLICY "users_update_own" ON users FOR UPDATE
    USING (id::TEXT = (auth.jwt() ->> 'sub'));

-- ============================================================
-- Full-Text Search (FTS) on statutes
-- ============================================================

ALTER TABLE statutes ADD COLUMN IF NOT EXISTS fts_vector TSVECTOR;
CREATE INDEX IF NOT EXISTS idx_statutes_fts ON statutes USING GIN(fts_vector);

-- FTS trigger function
CREATE OR REPLACE FUNCTION statutes_fts_trigger()
RETURNS TRIGGER AS $$
BEGIN
    NEW.fts_vector = to_tsvector('english',
        COALESCE(NEW.title, '') || ' ' || COALESCE(NEW.full_text, '')
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Drop + recreate FTS trigger
DROP TRIGGER IF EXISTS statutes_fts_update ON statutes;
CREATE TRIGGER statutes_fts_update
    BEFORE INSERT OR UPDATE ON statutes
    FOR EACH ROW EXECUTE FUNCTION statutes_fts_trigger();

-- Backfill FTS vector for any existing rows
UPDATE statutes
SET fts_vector = to_tsvector('english',
    COALESCE(title, '') || ' ' || COALESCE(full_text, '')
)
WHERE fts_vector IS NULL;
