"""Pydantic v2 request and response schemas for TrialMatch REST API.

Using strict Pydantic models gives us two benefits automatically:
1. Runtime input validation (bad types/ages/statuses are rejected with HTTP 422).
2. Rich, accurate OpenAPI / Swagger documentation at `/docs` (AC-10).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


# --- Consistent Error Schema ---
class ErrorResponse(BaseModel):
    error_code: str
    message: str
    request_id: str | None = None
    details: Any = None


# --- Pagination Wrapper ---
class PaginatedMeta(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int


# --- Health ---
class HealthResponse(BaseModel):
    status: str
    database: str
    app_name: str
    environment: str


# --- Auth ---
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    email: str
    full_name: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: Literal["standard", "approver"]
    is_active: bool
    created_at: datetime


# --- Patients (FR-M03, synthetic only) ---
class PatientBase(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=150)
    age: int = Field(..., ge=0, le=120)
    sex: Literal["MALE", "FEMALE", "OTHER"]
    diagnoses: list[str] = Field(default_factory=list)
    current_medications: list[str] = Field(default_factory=list)
    city: str | None = Field(default=None, max_length=120)
    country: str = Field(..., min_length=2, max_length=120)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    lab_flags: dict[str, Any] = Field(default_factory=dict)
    is_synthetic: Literal[True] = Field(
        default=True,
        description="TrialMatch accepts de-identified synthetic profiles only.",
    )


class PatientCreate(PatientBase):
    external_code: str | None = Field(
        default=None,
        max_length=40,
        description="Optional synthetic code (auto-generated if omitted).",
    )


class PatientUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=150)
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["MALE", "FEMALE", "OTHER"] | None = None
    diagnoses: list[str] | None = None
    current_medications: list[str] | None = None
    city: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, min_length=2, max_length=120)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    lab_flags: dict[str, Any] | None = None


class PatientResponse(PatientBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    external_code: str
    created_by: int | None = None
    created_at: datetime
    updated_at: datetime


class PatientListResponse(BaseModel):
    items: list[PatientResponse]
    meta: PaginatedMeta


# --- Trials & Search (FR-M04, FR-S01 MeSH) ---
class MeshTerm(BaseModel):
    id: str
    term: str
    source: str = "taxonomy"


class MeshAncestor(BaseModel):
    id: str
    term: str


class MeshMatchedTerm(BaseModel):
    id: str
    term: str
    relation: str


class MeshExpansionInfo(BaseModel):
    query: str
    descriptor_ids: list[str] = Field(default_factory=list)
    hierarchy_ids: list[str] = Field(default_factory=list)
    matched_terms: list[MeshMatchedTerm] = Field(default_factory=list)


class MeshCatalogItem(BaseModel):
    id: str
    term: str
    kind: Literal["descriptor", "category"]
    synonyms: list[str] = Field(default_factory=list)
    ancestors: list[MeshAncestor] = Field(default_factory=list)


class TrialSiteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    site_index: int
    facility: str
    city: str | None = None
    state: str | None = None
    country: str
    site_status: str
    latitude: float | None = None
    longitude: float | None = None


class EligibilityCriterionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    criterion_type: str
    criterion_index: int
    criterion_text: str


class TrialSearchHit(BaseModel):
    nct_id: str
    brief_title: str
    overall_status: str
    phases: str
    primary_phase: str
    conditions: str
    primary_condition: str
    min_age_years: float | None = None
    max_age_years: float | None = None
    sex: str
    enrollment_count: int | None = None
    last_update_post_date: str | None = None
    facility: str
    city: str | None = None
    country: str
    latitude: float | None = None
    longitude: float | None = None
    distance_km: float | None = None
    distance_band: str | None = None
    fit_score: float = Field(
        ...,
        description="Non-demographic fit score (0-100): condition, phase, distance, lab readiness.",
    )
    score_breakdown: dict[str, float] = Field(default_factory=dict)
    protocol_eligible: bool | None = Field(
        default=None,
        description="Separate clinical protocol gate check (age/sex) from ClinicalTrials.gov.",
    )
    protocol_notes: list[str] = Field(default_factory=list)
    mesh_terms: list[MeshTerm] = Field(default_factory=list)
    match_type: Literal["exact", "mesh_synonym", "mesh_hierarchy", "filter", "none"] = "none"
    matched_mesh_terms: list[str] = Field(default_factory=list)


class TrialSearchResponse(BaseModel):
    items: list[TrialSearchHit]
    meta: PaginatedMeta
    search_time_ms: float
    mesh_expansion: MeshExpansionInfo | None = None


class TrialDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    nct_id: str
    brief_title: str
    official_title: str | None = None
    brief_summary: str | None = None
    arms_interventions_text: str | None = None
    overall_status: str
    phases: str
    primary_phase: str
    conditions: str
    primary_condition: str
    mesh_terms: list[MeshTerm] = Field(default_factory=list)
    mesh_ancestors: list[MeshAncestor] = Field(default_factory=list)
    eligibility_criteria: str
    minimum_age_raw: str | None = None
    maximum_age_raw: str | None = None
    min_age_years: float | None = None
    max_age_years: float | None = None
    sex: str
    healthy_volunteers: bool
    enrollment_count: int | None = None
    last_update_post_date: str | None = None
    ingestion_date: str
    sites: list[TrialSiteResponse] = Field(default_factory=list)
    criteria: list[EligibilityCriterionResponse] = Field(default_factory=list)


class TrialFilterOptionsResponse(BaseModel):
    conditions: list[str]
    phases: list[str]
    countries: list[str]
    distance_bands: list[str]
    mesh_categories: list[MeshAncestor] = Field(default_factory=list)


# --- Trial Site Map View (FR-S02) ---
class PatientLocationPoint(BaseModel):
    city: str | None = None
    country: str
    latitude: float
    longitude: float


class TrialMapSitePoint(BaseModel):
    site_id: int
    nct_id: str
    brief_title: str
    primary_condition: str
    primary_phase: str
    phases: str
    facility: str
    city: str | None = None
    country: str
    latitude: float
    longitude: float
    enrollment_count: int | None = None
    distance_km: float | None = None
    distance_band: str | None = None
    fit_score: float
    protocol_eligible: bool | None = None
    protocol_notes: list[str] = Field(default_factory=list)
    match_type: Literal["exact", "mesh_synonym", "mesh_hierarchy", "filter", "none"] = "none"
    matched_mesh_terms: list[str] = Field(default_factory=list)


class TrialMapClusterPoint(BaseModel):
    id: str
    latitude: float
    longitude: float
    site_count: int
    trial_count: int
    max_fit_score: float
    eligible_count: int = 0
    ineligible_count: int = 0
    sample_location: str
    bounds: list[float] = Field(
        ...,
        description="Cluster extent [min_lon, min_lat, max_lon, max_lat] for drilldown zoom.",
    )


class TrialMapSitesResponse(BaseModel):
    mode: Literal["sites", "clusters"] = "sites"
    zoom: int | None = None
    cell_deg: float | None = None
    items: list[TrialMapSitePoint]
    clusters: list[TrialMapClusterPoint] = Field(default_factory=list)
    total_matching_sites: int
    mappable_sites: int
    missing_coords_count: int
    truncated: bool
    limit: int
    query_time_ms: float
    mesh_expansion: MeshExpansionInfo | None = None
    patient_location: PatientLocationPoint | None = None


# --- Pre-Screening Agent (FR-M06, AC-04, AC-13) ---
class ScreeningRunRequest(BaseModel):
    nct_id: str = Field(..., pattern=r"^NCT\d{8}$")
    create_draft_referral: bool = True


class CriterionEvaluation(BaseModel):
    criterion_index: int
    criterion_type: str
    criterion_text: str
    status: Literal["met", "not_met", "unknown"]
    evaluation_method: Literal["rule", "llm", "rule+llm"]
    rationale: str
    missing_lab: str | None = None
    missing_lab_key: str | None = None
    citation: str


class ToolTraceEntry(BaseModel):
    step: int
    tool_name: str
    inputs: dict[str, Any]
    output_summary: str
    duration_ms: float
    error: str | None = None


class ScreeningRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: int
    nct_id: str
    requested_by: int | None = None
    recommendation: str
    fit_score: float | None = None
    criteria_evaluation: list[dict[str, Any]]
    tool_trace: list[dict[str, Any]]
    citations: list[dict[str, Any]]
    status: str
    error_message: str | None = None
    duration_ms: int | None = None
    draft_referral_id: int | None = None
    created_at: datetime


# --- RAG Chat (FR-M05, AC-05, AC-12) ---
class ChatRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)
    nct_id: str | None = Field(default=None, pattern=r"^NCT\d{8}$")
    condition: str | None = None
    phase: str | None = None
    min_age: float | None = Field(default=None, ge=0, le=120)
    top_k: int | None = Field(default=None, ge=1, le=15)


class Citation(BaseModel):
    nct_id: str
    section: str
    chunk_index: int
    score: float
    snippet: str


class ChatResponse(BaseModel):
    question: str
    answer: str
    abstained: bool
    citations: list[Citation]
    model_used: str
    retrieval_time_ms: float


# --- Referrals & Audit Log (FR-M07, AC-06) ---
class ReferralCreate(BaseModel):
    patient_id: int
    nct_id: str = Field(..., pattern=r"^NCT\d{8}$")
    screening_run_id: int | None = None
    rationale: str = Field(default="", max_length=4000)
    coordinator_notes: str | None = Field(default=None, max_length=2000)


class ReferralActionRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=2000)


class ReferralResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: int
    nct_id: str
    screening_run_id: int | None = None
    status: Literal["DRAFT", "PENDING_APPROVAL", "REFERRED", "REJECTED"]
    rationale: str
    coordinator_notes: str | None = None
    created_by: int | None = None
    approved_by: int | None = None
    approved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ReferralListResponse(BaseModel):
    items: list[ReferralResponse]
    meta: PaginatedMeta


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_type: str
    entity_id: int
    action: str
    old_status: str | None = None
    new_status: str | None = None
    actor_user_id: int | None = None
    actor_email: str
    notes: str | None = None
    created_at: datetime


# --- Pipeline & Dashboard ---
class DQCheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    check_name: str
    passed: bool
    failed_count: int
    total_count: int
    severity: str
    details: str
    checked_at: datetime


class PipelineRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ingestion_date: str
    status: str
    trigger_mode: str = "manual"
    since_date: str | None = None
    studies_count: int
    new_studies_count: int = 0
    updated_studies_count: int = 0
    unchanged_studies_count: int = 0
    chunks_reindexed_count: int = 0
    sites_count: int
    criteria_count: int
    dq_passed: bool
    notes: str
    completed_at: datetime
    dq_checks: list[DQCheckResponse] = Field(default_factory=list)


# --- Saved Searches (FR-G01) ---
class SavedSearchFilters(BaseModel):
    condition: str | None = Field(default=None, max_length=120)
    phase: str | None = Field(default=None, max_length=60)
    country: str | None = Field(default=None, max_length=120)
    distance_band: str | None = Field(default=None, max_length=40)
    q: str | None = Field(default=None, max_length=200)
    expand_mesh: bool = False


class SavedSearchCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    patient_id: int | None = None
    filters: SavedSearchFilters = Field(default_factory=SavedSearchFilters)
    notify_on_change: bool = True


class SavedSearchUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    patient_id: int | None = None
    filters: SavedSearchFilters | None = None
    notify_on_change: bool | None = None


class SavedSearchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    patient_id: int | None = None
    name: str
    filters: dict[str, Any] = Field(default_factory=dict)
    notify_on_change: bool = True
    last_run_at: datetime | None = None
    last_result_count: int | None = None
    last_new_match_count: int = 0
    created_at: datetime
    updated_at: datetime


class SavedSearchListResponse(BaseModel):
    items: list[SavedSearchResponse]
    meta: PaginatedMeta


class SavedSearchRunResponse(BaseModel):
    saved_search: SavedSearchResponse
    items: list[TrialSearchHit]
    meta: PaginatedMeta
    search_time_ms: float
    new_match_count: int


class ConditionSummaryItem(BaseModel):
    primary_condition: str
    primary_phase: str
    country: str
    trial_count: int
    site_count: int
    total_enrollment: int


class DashboardSummaryResponse(BaseModel):
    total_trials: int
    recruiting_trials: int
    total_sites: int
    total_patients: int
    total_referrals: int
    pending_referrals: int
    approved_referrals: int
    total_screening_runs: int
    latest_dq_passed: bool | None = None
    condition_breakdown: list[ConditionSummaryItem]
