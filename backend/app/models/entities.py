"""Database schema models for TrialMatch (Section 6.3).

Core 8 tables required by the assignment:
  1. users
  2. patients
  3. trials
  4. trial_sites
  5. eligibility_criteria
  6. screening_runs
  7. referrals
  8. audit_log

Supporting tables for Gold summaries, data quality observability, and RAG vectors:
  9. condition_recruitment_summary
 10. pipeline_runs
 11. dq_check_results
 12. criteria_chunks (pgvector embeddings)
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base

# Use native JSONB on PostgreSQL and standard JSON on SQLite (for fast unit tests)
JSONType = JSON().with_variant(JSONB(), "postgresql")

try:
    from pgvector.sqlalchemy import Vector

    EmbeddingType = JSON().with_variant(Vector(384), "postgresql")
except Exception:  # pragma: no cover - fallback when pgvector package not installed yet
    EmbeddingType = JSONType


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('standard', 'approver')", name="ck_users_role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="standard")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class Patient(Base):
    __tablename__ = "patients"
    __table_args__ = (
        CheckConstraint("age >= 0 AND age <= 120", name="ck_patients_age"),
        CheckConstraint("sex IN ('MALE', 'FEMALE', 'OTHER')", name="ck_patients_sex"),
        CheckConstraint("is_synthetic = TRUE", name="ck_patients_synthetic_only"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(150), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    sex: Mapped[str] = mapped_column(String(10), nullable=False)
    diagnoses: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    current_medications: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    country: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    lab_flags: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class Trial(Base):
    __tablename__ = "trials"
    __table_args__ = (
        CheckConstraint("sex IN ('ALL', 'MALE', 'FEMALE')", name="ck_trials_sex"),
        CheckConstraint(
            "min_age_years IS NULL OR max_age_years IS NULL OR min_age_years <= max_age_years",
            name="ck_trials_age_range",
        ),
        Index(
            "ix_trials_cond_phase_status", "primary_condition", "primary_phase", "overall_status"
        ),
    )

    nct_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    brief_title: Mapped[str] = mapped_column(Text, nullable=False)
    official_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    brief_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    arms_interventions_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    overall_status: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    phases: Mapped[str] = mapped_column(String(100), nullable=False)
    primary_phase: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    conditions: Mapped[str] = mapped_column(Text, nullable=False)
    primary_condition: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    mesh_terms: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    mesh_ancestors: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    mesh_ids: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    eligibility_criteria: Mapped[str] = mapped_column(Text, nullable=False, default="")
    minimum_age_raw: Mapped[str | None] = mapped_column(String(40), nullable=True)
    maximum_age_raw: Mapped[str | None] = mapped_column(String(40), nullable=True)
    min_age_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_age_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    sex: Mapped[str] = mapped_column(String(10), nullable=False, default="ALL")
    healthy_volunteers: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    enrollment_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_update_post_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    ingestion_date: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    sites: Mapped[list[TrialSite]] = relationship(
        back_populates="trial", cascade="all, delete-orphan"
    )
    criteria: Mapped[list[EligibilityCriterion]] = relationship(
        back_populates="trial", cascade="all, delete-orphan"
    )


class TrialSite(Base):
    __tablename__ = "trial_sites"
    __table_args__ = (
        UniqueConstraint(
            "nct_id", "facility", "city_norm", "country", name="uq_trial_site_identity"
        ),
        Index("ix_trial_sites_country", "country"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nct_id: Mapped[str] = mapped_column(
        String(16), ForeignKey("trials.nct_id", ondelete="CASCADE"), nullable=False, index=True
    )
    site_index: Mapped[int] = mapped_column(Integer, nullable=False)
    facility: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str | None] = mapped_column(String(150), nullable=True)
    # Generated column avoids PostgreSQL NULL != NULL duplicate loophole in UNIQUE constraints
    city_norm: Mapped[str] = mapped_column(
        String(150), Computed("COALESCE(city, '')", persisted=True), nullable=False
    )
    state: Mapped[str | None] = mapped_column(String(150), nullable=True)
    country: Mapped[str] = mapped_column(String(120), nullable=False)
    site_status: Mapped[str] = mapped_column(String(40), nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)

    trial: Mapped[Trial] = relationship(back_populates="sites")


class EligibilityCriterion(Base):
    __tablename__ = "eligibility_criteria"
    __table_args__ = (
        CheckConstraint(
            "criterion_type IN ('inclusion', 'exclusion', 'general')", name="ck_elig_type"
        ),
        UniqueConstraint("nct_id", "criterion_index", name="uq_elig_nct_idx"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nct_id: Mapped[str] = mapped_column(
        String(16), ForeignKey("trials.nct_id", ondelete="CASCADE"), nullable=False, index=True
    )
    criterion_type: Mapped[str] = mapped_column(String(20), nullable=False)
    criterion_index: Mapped[int] = mapped_column(Integer, nullable=False)
    criterion_text: Mapped[str] = mapped_column(Text, nullable=False)

    trial: Mapped[Trial] = relationship(back_populates="criteria")


class ScreeningRun(Base):
    __tablename__ = "screening_runs"
    __table_args__ = (
        CheckConstraint(
            "recommendation IN ('REFER', 'REVIEW', 'DO_NOT_REFER')",
            name="ck_screening_recommendation",
        ),
        CheckConstraint("status IN ('COMPLETED', 'FAILED', 'TIMEOUT')", name="ck_screening_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nct_id: Mapped[str] = mapped_column(
        String(16), ForeignKey("trials.nct_id", ondelete="CASCADE"), nullable=False, index=True
    )
    requested_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    recommendation: Mapped[str] = mapped_column(String(30), nullable=False)
    fit_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    criteria_evaluation: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    tool_trace: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    citations: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="COMPLETED")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class Referral(Base):
    __tablename__ = "referrals"
    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT', 'PENDING_APPROVAL', 'REFERRED', 'REJECTED')",
            name="ck_referrals_status",
        ),
        # Defense-in-depth (AC-06): database itself forbids 'REFERRED' without approver + timestamp
        CheckConstraint(
            "status <> 'REFERRED' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL)",
            name="ck_referrals_approval_required",
        ),
        Index("ix_referrals_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nct_id: Mapped[str] = mapped_column(
        String(16), ForeignKey("trials.nct_id", ondelete="CASCADE"), nullable=False, index=True
    )
    screening_run_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("screening_runs.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="PENDING_APPROVAL")
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    coordinator_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_entity", "entity_type", "entity_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    old_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    new_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_email: Mapped[str] = mapped_column(String(255), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ConditionRecruitmentSummary(Base):
    __tablename__ = "condition_recruitment_summary"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    primary_condition: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    primary_phase: Mapped[str] = mapped_column(String(40), nullable=False)
    country: Mapped[str] = mapped_column(String(120), nullable=False)
    trial_count: Mapped[int] = mapped_column(Integer, nullable=False)
    site_count: Mapped[int] = mapped_column(Integer, nullable=False)
    total_enrollment: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ingestion_date: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    trigger_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")
    since_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    studies_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    new_studies_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_studies_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unchanged_studies_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunks_reindexed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sites_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    criteria_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dq_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    dq_checks: Mapped[list[DQCheckResult]] = relationship(
        back_populates="pipeline_run", cascade="all, delete-orphan"
    )


class SavedSearch(Base):
    """Coordinator-owned saved trial filter query with delta tracking (FR-G01)."""

    __tablename__ = "saved_searches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("patients.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    filters: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    notify_on_change: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_result_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_new_match_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class DQCheckResult(Base):
    __tablename__ = "dq_check_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pipeline_run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pipeline_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    check_name: Mapped[str] = mapped_column(String(80), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="error")
    details: Mapped[str] = mapped_column(Text, nullable=False, default="")
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    pipeline_run: Mapped[PipelineRun] = relationship(back_populates="dq_checks")


class CriteriaChunk(Base):
    """RAG knowledge corpus chunks + 384-dim sentence-transformers embeddings (pgvector)."""

    __tablename__ = "criteria_chunks"
    __table_args__ = (
        UniqueConstraint("nct_id", "section", "chunk_index", name="uq_chunk_identity"),
        Index("ix_chunks_nct_section", "nct_id", "section"),
        Index("ix_chunks_condition_phase", "primary_condition", "primary_phase"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nct_id: Mapped[str] = mapped_column(
        String(16), ForeignKey("trials.nct_id", ondelete="CASCADE"), nullable=False, index=True
    )
    section: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # inclusion|exclusion|brief_summary|arms_interventions
    criterion_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    primary_condition: Mapped[str] = mapped_column(String(120), nullable=False)
    primary_phase: Mapped[str] = mapped_column(String(40), nullable=False)
    min_age_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_age_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    sex: Mapped[str] = mapped_column(String(10), nullable=False, default="ALL")
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    embedding: Mapped[list[float]] = mapped_column(EmbeddingType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
