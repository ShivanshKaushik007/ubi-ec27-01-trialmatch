"""Initial TrialMatch schema migration (PostgreSQL 16 + pgvector).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-25
"""

from __future__ import annotations

from pathlib import Path

from alembic import op

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA_SQL_PATH = Path(__file__).resolve().parents[3] / "infra" / "postgres" / "schema.sql"


def upgrade() -> None:
    """Apply the canonical PostgreSQL + pgvector schema from infra/postgres/schema.sql."""
    sql = SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    # exec_driver_sql sends raw DDL directly without SQLAlchemy parameter parsing
    op.get_bind().exec_driver_sql(sql)


def downgrade() -> None:
    """Drop all TrialMatch tables and views in reverse dependency order."""
    op.execute(
        """
        DROP VIEW IF EXISTS trial_search_view;
        DROP TABLE IF EXISTS criteria_chunks;
        DROP TABLE IF EXISTS dq_check_results;
        DROP TABLE IF EXISTS pipeline_runs;
        DROP TABLE IF EXISTS condition_recruitment_summary;
        DROP TABLE IF EXISTS audit_log;
        DROP TABLE IF EXISTS referrals;
        DROP TABLE IF EXISTS screening_runs;
        DROP TABLE IF EXISTS eligibility_criteria;
        DROP TABLE IF EXISTS trial_sites;
        DROP TABLE IF EXISTS trials;
        DROP TABLE IF EXISTS patients;
        DROP TABLE IF EXISTS users;
        """
    )
