-- ============================================================
-- SMART NEXUS M2M — Database Initialization
-- بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
-- لا إله إلا الله محمد رسول الله
-- ============================================================

-- Core memory / agent state tables

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Agent audit log (immutable)
CREATE TABLE IF NOT EXISTS nexus_audit (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ts          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    event       TEXT NOT NULL,
    agent       TEXT,
    node        TEXT,
    details     JSONB,
    risk_level  TEXT DEFAULT 'LOW',
    version     TEXT
);
CREATE INDEX ON nexus_audit (ts DESC);
CREATE INDEX ON nexus_audit (event);

-- Dev task queue
CREATE TABLE IF NOT EXISTS nexus_tasks (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    description TEXT,
    category    TEXT,
    priority    INT DEFAULT 3,
    status      TEXT DEFAULT 'pending',
    model       TEXT,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    started_at  TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    error       TEXT,
    source      TEXT DEFAULT 'manual'
);
CREATE INDEX ON nexus_tasks (status);
CREATE INDEX ON nexus_tasks (priority);

-- Evolution discoveries
CREATE TABLE IF NOT EXISTS nexus_discoveries (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name            TEXT NOT NULL,
    url             TEXT,
    source          TEXT,
    relevance_score INT DEFAULT 0,
    staged          BOOL DEFAULT FALSE,
    deployed        BOOL DEFAULT FALSE,
    confirmed       BOOL DEFAULT FALSE,
    stars           INT DEFAULT 0,
    description     TEXT,
    discovered_at   TIMESTAMPTZ DEFAULT NOW(),
    staged_at       TIMESTAMPTZ,
    deployed_at     TIMESTAMPTZ,
    benchmark_data  JSONB
);
CREATE INDEX ON nexus_discoveries (relevance_score DESC);
CREATE INDEX ON nexus_discoveries (deployed);

-- Skill registry
CREATE TABLE IF NOT EXISTS nexus_skills (
    name          TEXT PRIMARY KEY,
    path          TEXT,
    hash          TEXT,
    capabilities  JSONB,
    size_bytes    INT,
    loaded_at     TIMESTAMPTZ DEFAULT NOW()
);

-- Prompt library
CREATE TABLE IF NOT EXISTS nexus_prompts (
    id            TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    category      TEXT,
    prompt        TEXT,
    tags          JSONB,
    score         FLOAT DEFAULT 0.5,
    uses          INT DEFAULT 0,
    added_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Install log
CREATE TABLE IF NOT EXISTS nexus_installs (
    id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    item      TEXT NOT NULL,
    status    TEXT,
    details   TEXT,
    ts        TIMESTAMPTZ DEFAULT NOW()
);

-- System config store
CREATE TABLE IF NOT EXISTS nexus_config (
    key       TEXT PRIMARY KEY,
    value     JSONB,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Seed with default config entries
INSERT INTO nexus_config (key, value) VALUES
    ('system_name',    '"Smart Nexus M2M"'),
    ('system_version', '"vSovereign-1.0"'),
    ('gate_mode',      '"strict"'),
    ('local_first',    'true'),
    ('auto_commit',    'true')
ON CONFLICT (key) DO NOTHING;
