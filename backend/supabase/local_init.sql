-- ============================================================
-- Nizam-e-Qanoon -- Local PostgreSQL Initialization
-- ============================================================
-- This script adapts schema.sql for local Docker PostgreSQL.
-- Supabase-specific features (auth.jwt(), RLS) are replaced
-- with permissive local equivalents.
-- ============================================================

-- ── Extensions ──────────────────────────────────────────────
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- ── Enum type ───────────────────────────────────────────────
DO $$
BEGIN
    CREATE TYPE citation_type_enum AS ENUM (
        'interprets', 'applies', 'overrules',
        'distinguishes', 'follows', 'approved'
    );
EXCEPTION
    WHEN duplicate_object THEN RAISE NOTICE 'citation_type_enum already exists';
END;
$$;

-- ── Users ───────────────────────────────────────────────────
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

-- ── Statutes ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS statutes (
    id          BIGSERIAL PRIMARY KEY,
    title       VARCHAR(500) NOT NULL,
    short_title VARCHAR(255),
    year        INTEGER,
    category    VARCHAR(100),
    full_text   TEXT,
    sections    JSONB DEFAULT '[]',
    source_url  VARCHAR(500),
    is_active   BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ── Judgments ───────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS judgments (
    id              BIGSERIAL PRIMARY KEY,
    case_title      VARCHAR(500) NOT NULL,
    citation        VARCHAR(255),
    court           VARCHAR(255),
    judge           VARCHAR(255),
    date_decided    DATE,
    full_text       TEXT,
    head_notes      TEXT,
    source_url      VARCHAR(500),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── Citation: Statute → Judgment ────────────────────────────
CREATE TABLE IF NOT EXISTS statute_judgment_citations (
    id           BIGSERIAL PRIMARY KEY,
    statute_id   BIGINT REFERENCES statutes(id) ON DELETE CASCADE,
    judgment_id  BIGINT REFERENCES judgments(id) ON DELETE CASCADE,
    section_ref  VARCHAR(100),
    citation_type citation_type_enum DEFAULT 'applies',
    context_snippet TEXT,
    created_at   TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (statute_id, judgment_id, section_ref)
);

-- ── Citation: Judgment → Judgment ───────────────────────────
CREATE TABLE IF NOT EXISTS judgment_judgment_citations (
    id                BIGSERIAL PRIMARY KEY,
    citing_judgment   BIGINT REFERENCES judgments(id) ON DELETE CASCADE,
    cited_judgment    BIGINT REFERENCES judgments(id) ON DELETE CASCADE,
    citation_type     citation_type_enum DEFAULT 'follows',
    context_snippet   TEXT,
    created_at        TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (citing_judgment, cited_judgment)
);

-- ── Procedural Guides ───────────────────────────────────────
CREATE TABLE IF NOT EXISTS procedural_guides (
    id           BIGSERIAL PRIMARY KEY,
    slug         VARCHAR(100) UNIQUE NOT NULL,
    title_en     VARCHAR(500) NOT NULL,
    title_ur     VARCHAR(500),
    summary_en   TEXT,
    summary_ur   TEXT,
    steps        JSONB NOT NULL DEFAULT '[]',
    related_laws JSONB DEFAULT '[]',
    category     VARCHAR(100),
    created_at   TIMESTAMPTZ DEFAULT NOW(),
    updated_at   TIMESTAMPTZ DEFAULT NOW()
);

-- ── Document Templates ──────────────────────────────────────
CREATE TABLE IF NOT EXISTS document_templates (
    id               BIGSERIAL PRIMARY KEY,
    slug             VARCHAR(100) UNIQUE NOT NULL,
    title_en         VARCHAR(500) NOT NULL,
    title_ur         VARCHAR(500),
    description      TEXT,
    template_type    VARCHAR(50),
    latex_template   TEXT,
    interview_schema JSONB DEFAULT '[]',
    stamp_value_pkr  INTEGER DEFAULT 0,
    created_at       TIMESTAMPTZ DEFAULT NOW(),
    updated_at       TIMESTAMPTZ DEFAULT NOW()
);

-- ── Indexes ─────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_statutes_category ON statutes(category);
CREATE INDEX IF NOT EXISTS idx_statutes_year ON statutes(year);
CREATE INDEX IF NOT EXISTS idx_statutes_title_trgm ON statutes USING GIN(title gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_judgments_court ON judgments(court);
CREATE INDEX IF NOT EXISTS idx_judgments_date ON judgments(date_decided);
CREATE INDEX IF NOT EXISTS idx_judgments_citation ON judgments(citation);
CREATE INDEX IF NOT EXISTS idx_sjc_statute ON statute_judgment_citations(statute_id);
CREATE INDEX IF NOT EXISTS idx_sjc_judgment ON statute_judgment_citations(judgment_id);
CREATE INDEX IF NOT EXISTS idx_jjc_citing ON judgment_judgment_citations(citing_judgment);
CREATE INDEX IF NOT EXISTS idx_jjc_cited ON judgment_judgment_citations(cited_judgment);
CREATE INDEX IF NOT EXISTS idx_guides_slug ON procedural_guides(slug);
CREATE INDEX IF NOT EXISTS idx_templates_slug ON document_templates(slug);

-- ── Updated-at trigger function ─────────────────────────────
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ── Updated-at triggers ─────────────────────────────────────
DROP TRIGGER IF EXISTS update_users_updated_at ON users;
CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_statutes_updated_at ON statutes;
CREATE TRIGGER update_statutes_updated_at
    BEFORE UPDATE ON statutes
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_judgments_updated_at ON judgments;
CREATE TRIGGER update_judgments_updated_at
    BEFORE UPDATE ON judgments
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_guides_updated_at ON procedural_guides;
CREATE TRIGGER update_guides_updated_at
    BEFORE UPDATE ON procedural_guides
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_templates_updated_at ON document_templates;
CREATE TRIGGER update_templates_updated_at
    BEFORE UPDATE ON document_templates
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ── Full-Text Search on statutes ────────────────────────────
ALTER TABLE statutes ADD COLUMN IF NOT EXISTS fts_vector TSVECTOR;
CREATE INDEX IF NOT EXISTS idx_statutes_fts ON statutes USING GIN(fts_vector);

CREATE OR REPLACE FUNCTION statutes_fts_trigger()
RETURNS TRIGGER AS $$
BEGIN
    NEW.fts_vector = to_tsvector('english',
        COALESCE(NEW.title, '') || ' ' || COALESCE(NEW.full_text, '')
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS statutes_fts_update ON statutes;
CREATE TRIGGER statutes_fts_update
    BEFORE INSERT OR UPDATE ON statutes
    FOR EACH ROW EXECUTE FUNCTION statutes_fts_trigger();

-- ── NOTE: RLS is NOT enabled for local dev ──────────────────
-- Supabase uses auth.jwt() for RLS policies which is not
-- available in standard PostgreSQL. RLS is only relevant
-- in production (Supabase). The app handles auth via JWT
-- middleware in FastAPI, so local dev is fully functional
-- without RLS.
-- ============================================================
