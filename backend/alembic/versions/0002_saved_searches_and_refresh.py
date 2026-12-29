"""Add saved_searches table and incremental refresh metadata columns (FR-G01).

Uses idempotent IF NOT EXISTS DDL so both:
- existing databases upgrading from 0001 -> 0002, and
- fresh databases running updated schema.sql via 0001 -> 0002
succeed cleanly without duplicate table/column errors.

Revision ID: 0002_saved_searches_and_refresh
Revises: 0001_initial_schema
Create Date: 2026-12-29
"""

from __future__ import annotations

from alembic import op

revision = "0002_saved_searches_and_refresh"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create saved_searches and add weekly refresh diff columns to pipeline_runs."""
    op.get_bind().exec_driver_sql(
        """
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

        ALTER TABLE pipeline_runs
            ADD COLUMN IF NOT EXISTS trigger_mode VARCHAR(20) NOT NULL DEFAULT 'manual';
        ALTER TABLE pipeline_runs
            ADD COLUMN IF NOT EXISTS since_date VARCHAR(20);
        ALTER TABLE pipeline_runs
            ADD COLUMN IF NOT EXISTS new_studies_count INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE pipeline_runs
            ADD COLUMN IF NOT EXISTS updated_studies_count INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE pipeline_runs
            ADD COLUMN IF NOT EXISTS unchanged_studies_count INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE pipeline_runs
            ADD COLUMN IF NOT EXISTS chunks_reindexed_count INTEGER NOT NULL DEFAULT 0;
        """
    )


def downgrade() -> None:
    """Remove saved_searches table and refresh metadata columns from pipeline_runs."""
    op.get_bind().exec_driver_sql(
        """
        DROP TABLE IF EXISTS saved_searches;

        ALTER TABLE pipeline_runs
            DROP COLUMN IF EXISTS chunks_reindexed_count,
            DROP COLUMN IF EXISTS unchanged_studies_count,
            DROP COLUMN IF EXISTS updated_studies_count,
            DROP COLUMN IF EXISTS new_studies_count,
            DROP COLUMN IF EXISTS since_date,
            DROP COLUMN IF EXISTS trigger_mode;
        """
    )
