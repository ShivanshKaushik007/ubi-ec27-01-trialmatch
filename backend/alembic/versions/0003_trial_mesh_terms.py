"""Add MeSH JSONB columns, GIN index, and view columns to trials (FR-S01).

Uses idempotent IF NOT EXISTS DDL so both:
- existing databases upgrading from 0002 -> 0003, and
- fresh databases running updated schema.sql via 0001 -> 0002 -> 0003
succeed cleanly without duplicate column/index errors.

Revision ID: 0003_trial_mesh_terms
Revises: 0002_saved_searches_and_refresh
Create Date: 2026-12-29
"""

from __future__ import annotations

from alembic import op

revision = "0003_trial_mesh_terms"
down_revision = "0002_saved_searches_and_refresh"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add mesh_terms, mesh_ancestors, and mesh_ids JSONB columns and update trial_search_view."""
    op.get_bind().exec_driver_sql(
        """
        ALTER TABLE trials
            ADD COLUMN IF NOT EXISTS mesh_terms JSONB NOT NULL DEFAULT '[]'::jsonb;
        ALTER TABLE trials
            ADD COLUMN IF NOT EXISTS mesh_ancestors JSONB NOT NULL DEFAULT '[]'::jsonb;
        ALTER TABLE trials
            ADD COLUMN IF NOT EXISTS mesh_ids JSONB NOT NULL DEFAULT '[]'::jsonb;

        CREATE INDEX IF NOT EXISTS ix_trials_mesh_ids_gin
            ON trials USING gin (mesh_ids);

        -- Append columns only at the end so PostgreSQL CREATE OR REPLACE VIEW succeeds cleanly.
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
        """
    )


def downgrade() -> None:
    """Restore trial_search_view and remove MeSH columns and GIN index from trials."""
    op.get_bind().exec_driver_sql(
        """
        DROP VIEW IF EXISTS trial_search_view;
        CREATE VIEW trial_search_view AS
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
            s.longitude
        FROM trials t
        INNER JOIN trial_sites s ON s.nct_id = t.nct_id
        WHERE t.overall_status = 'RECRUITING';

        DROP INDEX IF EXISTS ix_trials_mesh_ids_gin;

        ALTER TABLE trials
            DROP COLUMN IF EXISTS mesh_ids,
            DROP COLUMN IF EXISTS mesh_ancestors,
            DROP COLUMN IF EXISTS mesh_terms;
        """
    )
