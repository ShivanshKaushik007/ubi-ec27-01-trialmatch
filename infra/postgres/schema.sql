-- TrialMatch (UBI-EC27-01) — Complete PostgreSQL 16 + pgvector Schema
-- Mirrors backend/alembic/versions/0001_initial_schema.py for easy inspection and runbook reference.

CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Users & RBAC
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'standard' CHECK (role IN ('standard', 'approver')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Synthetic Patients ONLY (enforced by CHECK constraint)
CREATE TABLE IF NOT EXISTS patients (
    id SERIAL PRIMARY KEY,
    external_code VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(150) NOT NULL,
    age INTEGER NOT NULL CHECK (age >= 0 AND age <= 120),
    sex VARCHAR(10) NOT NULL CHECK (sex IN ('MALE', 'FEMALE', 'OTHER')),
    diagnoses JSONB NOT NULL DEFAULT '[]'::jsonb,
    current_medications JSONB NOT NULL DEFAULT '[]'::jsonb,
    city VARCHAR(120),
    country VARCHAR(120) NOT NULL,
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    lab_flags JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE CHECK (is_synthetic = TRUE),
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_patients_country ON patients (country);

-- 3. Clinical Trials (Silver/Gold source)
CREATE TABLE IF NOT EXISTS trials (
    nct_id VARCHAR(16) PRIMARY KEY CHECK (nct_id ~ '^NCT[0-9]{8}$'),
    brief_title TEXT NOT NULL,
    official_title TEXT,
    brief_summary TEXT,
    arms_interventions_text TEXT,
    overall_status VARCHAR(40) NOT NULL,
    phases VARCHAR(100) NOT NULL,
    primary_phase VARCHAR(40) NOT NULL,
    conditions TEXT NOT NULL,
    primary_condition VARCHAR(120) NOT NULL,
    mesh_terms JSONB NOT NULL DEFAULT '[]'::jsonb,
    mesh_ancestors JSONB NOT NULL DEFAULT '[]'::jsonb,
    mesh_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    eligibility_criteria TEXT NOT NULL DEFAULT '',
    minimum_age_raw VARCHAR(40),
    maximum_age_raw VARCHAR(40),
    min_age_years DOUBLE PRECISION,
    max_age_years DOUBLE PRECISION,
    sex VARCHAR(10) NOT NULL DEFAULT 'ALL' CHECK (sex IN ('ALL', 'MALE', 'FEMALE')),
    healthy_volunteers BOOLEAN NOT NULL DEFAULT FALSE,
    enrollment_count INTEGER,
    last_update_post_date VARCHAR(20),
    ingestion_date VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (min_age_years IS NULL OR max_age_years IS NULL OR min_age_years <= max_age_years)
);
CREATE INDEX IF NOT EXISTS ix_trials_cond_phase_status ON trials (primary_condition, primary_phase, overall_status);
CREATE INDEX IF NOT EXISTS ix_trials_status ON trials (overall_status);
CREATE INDEX IF NOT EXISTS ix_trials_mesh_ids_gin ON trials USING gin (mesh_ids);

-- 4. Trial Sites (city_norm prevents NULL duplicates in UNIQUE constraint)
CREATE TABLE IF NOT EXISTS trial_sites (
    id SERIAL PRIMARY KEY,
    nct_id VARCHAR(16) NOT NULL REFERENCES trials(nct_id) ON DELETE CASCADE,
    site_index INTEGER NOT NULL,
    facility TEXT NOT NULL,
    city VARCHAR(150),
    city_norm VARCHAR(150) GENERATED ALWAYS AS (COALESCE(city, '')) STORED NOT NULL,
    state VARCHAR(150),
    country VARCHAR(120) NOT NULL,
    site_status VARCHAR(40) NOT NULL,
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    UNIQUE (nct_id, facility, city_norm, country)
);
CREATE INDEX IF NOT EXISTS ix_trial_sites_nct_id ON trial_sites (nct_id);
CREATE INDEX IF NOT EXISTS ix_trial_sites_country ON trial_sites (country);

-- 5. Eligibility Criteria Bullets
CREATE TABLE IF NOT EXISTS eligibility_criteria (
    id SERIAL PRIMARY KEY,
    nct_id VARCHAR(16) NOT NULL REFERENCES trials(nct_id) ON DELETE CASCADE,
    criterion_type VARCHAR(20) NOT NULL CHECK (criterion_type IN ('inclusion', 'exclusion', 'general')),
    criterion_index INTEGER NOT NULL,
    criterion_text TEXT NOT NULL,
    UNIQUE (nct_id, criterion_index)
);
CREATE INDEX IF NOT EXISTS ix_elig_nct_id ON eligibility_criteria (nct_id);

-- 6. Agent Screening Runs (stores criterion table + full tool-call trace for AC-13)
CREATE TABLE IF NOT EXISTS screening_runs (
    id SERIAL PRIMARY KEY,
    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    nct_id VARCHAR(16) NOT NULL REFERENCES trials(nct_id) ON DELETE CASCADE,
    requested_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    recommendation VARCHAR(30) NOT NULL CHECK (recommendation IN ('REFER', 'REVIEW', 'DO_NOT_REFER')),
    fit_score DOUBLE PRECISION,
    criteria_evaluation JSONB NOT NULL DEFAULT '[]'::jsonb,
    tool_trace JSONB NOT NULL DEFAULT '[]'::jsonb,
    citations JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(20) NOT NULL DEFAULT 'COMPLETED' CHECK (status IN ('COMPLETED', 'FAILED', 'TIMEOUT')),
    error_message TEXT,
    duration_ms INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_screening_patient ON screening_runs (patient_id);
CREATE INDEX IF NOT EXISTS ix_screening_nct ON screening_runs (nct_id);

-- 7. Referrals (database-level human approval gate for AC-06!)
CREATE TABLE IF NOT EXISTS referrals (
    id SERIAL PRIMARY KEY,
    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    nct_id VARCHAR(16) NOT NULL REFERENCES trials(nct_id) ON DELETE CASCADE,
    screening_run_id INTEGER REFERENCES screening_runs(id) ON DELETE SET NULL,
    status VARCHAR(25) NOT NULL DEFAULT 'PENDING_APPROVAL'
        CHECK (status IN ('DRAFT', 'PENDING_APPROVAL', 'REFERRED', 'REJECTED')),
    rationale TEXT NOT NULL DEFAULT '',
    coordinator_notes TEXT,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    approved_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (status <> 'REFERRED' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_referrals_status ON referrals (status);

-- 8. Audit Log (records every approval, rejection, and status change)
CREATE TABLE IF NOT EXISTS audit_log (
    id SERIAL PRIMARY KEY,
    entity_type VARCHAR(40) NOT NULL,
    entity_id INTEGER NOT NULL,
    action VARCHAR(40) NOT NULL,
    old_status VARCHAR(30),
    new_status VARCHAR(30),
    actor_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    actor_email VARCHAR(255) NOT NULL,
    notes TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_audit_entity ON audit_log (entity_type, entity_id);

-- 9. Gold Aggregate Summary (used by Dashboard charts)
CREATE TABLE IF NOT EXISTS condition_recruitment_summary (
    id SERIAL PRIMARY KEY,
    primary_condition VARCHAR(120) NOT NULL,
    primary_phase VARCHAR(40) NOT NULL,
    country VARCHAR(120) NOT NULL,
    trial_count INTEGER NOT NULL,
    site_count INTEGER NOT NULL,
    total_enrollment INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_summary_cond ON condition_recruitment_summary (primary_condition);

-- 10. Pipeline Runs & Data Quality Results (visible in Pipeline Dashboard)
CREATE TABLE IF NOT EXISTS pipeline_runs (
    id SERIAL PRIMARY KEY,
    ingestion_date VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL,
    trigger_mode VARCHAR(20) NOT NULL DEFAULT 'manual',
    since_date VARCHAR(20),
    studies_count INTEGER NOT NULL DEFAULT 0,
    new_studies_count INTEGER NOT NULL DEFAULT 0,
    updated_studies_count INTEGER NOT NULL DEFAULT 0,
    unchanged_studies_count INTEGER NOT NULL DEFAULT 0,
    chunks_reindexed_count INTEGER NOT NULL DEFAULT 0,
    sites_count INTEGER NOT NULL DEFAULT 0,
    criteria_count INTEGER NOT NULL DEFAULT 0,
    dq_passed BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT NOT NULL DEFAULT '',
    completed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 10b. Saved Searches (FR-G01)
CREATE TABLE IF NOT EXISTS saved_searches (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    patient_id INTEGER REFERENCES patients(id) ON DELETE SET NULL,
    name VARCHAR(120) NOT NULL,
    filters JSONB NOT NULL DEFAULT '{}'::jsonb,
    notify_on_change BOOLEAN NOT NULL DEFAULT TRUE,
    last_run_at TIMESTAMPTZ,
    last_result_count INTEGER,
    last_new_match_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_saved_searches_user_id ON saved_searches (user_id);

CREATE TABLE IF NOT EXISTS dq_check_results (
    id SERIAL PRIMARY KEY,
    pipeline_run_id INTEGER NOT NULL REFERENCES pipeline_runs(id) ON DELETE CASCADE,
    check_name VARCHAR(80) NOT NULL,
    passed BOOLEAN NOT NULL,
    failed_count INTEGER NOT NULL DEFAULT 0,
    total_count INTEGER NOT NULL DEFAULT 0,
    severity VARCHAR(20) NOT NULL DEFAULT 'error',
    details TEXT NOT NULL DEFAULT '',
    checked_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_dq_run_id ON dq_check_results (pipeline_run_id);

-- 11. RAG Vector Store (pgvector 384-dim for all-MiniLM-L6-v2)
CREATE TABLE IF NOT EXISTS criteria_chunks (
    id SERIAL PRIMARY KEY,
    nct_id VARCHAR(16) NOT NULL REFERENCES trials(nct_id) ON DELETE CASCADE,
    section VARCHAR(40) NOT NULL,
    criterion_type VARCHAR(20),
    chunk_index INTEGER NOT NULL,
    primary_condition VARCHAR(120) NOT NULL,
    primary_phase VARCHAR(40) NOT NULL,
    min_age_years DOUBLE PRECISION,
    max_age_years DOUBLE PRECISION,
    sex VARCHAR(10) NOT NULL DEFAULT 'ALL',
    chunk_text TEXT NOT NULL,
    content_hash VARCHAR(64) NOT NULL,
    embedding vector(384) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (nct_id, section, chunk_index)
);
CREATE INDEX IF NOT EXISTS ix_chunks_nct_section ON criteria_chunks (nct_id, section);
CREATE INDEX IF NOT EXISTS ix_chunks_cond_phase ON criteria_chunks (primary_condition, primary_phase);
CREATE INDEX IF NOT EXISTS ix_chunks_embedding_hnsw
    ON criteria_chunks USING hnsw (embedding vector_cosine_ops);

-- 12. Gold View: one row per recruiting trial and site (Section 6.4)
CREATE OR REPLACE VIEW trial_search_view AS
SELECT
    t.nct_id,
    t.brief_title,
    t.overall_status,
    t.phases,
    t.primary_phase,
    t.conditions,
    t.primary_condition,
    t.min_age_years,
    t.max_age_years,
    t.sex,
    t.enrollment_count,
    t.last_update_post_date,
    t.ingestion_date,
    s.id AS site_id,
    s.site_index,
    s.facility,
    s.city,
    s.state,
    s.country,
    s.site_status,
    s.latitude,
    s.longitude,
    t.mesh_terms,
    t.mesh_ancestors,
    t.mesh_ids
FROM trials t
INNER JOIN trial_sites s ON s.nct_id = t.nct_id
WHERE t.overall_status = 'RECRUITING';
