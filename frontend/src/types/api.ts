export type UserRole = "standard" | "approver";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  role: UserRole;
  email: string;
  full_name: string;
}

export interface PaginatedMeta {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface Patient {
  id: number;
  external_code: string;
  display_name: string;
  age: number;
  sex: "MALE" | "FEMALE" | "OTHER";
  diagnoses: string[];
  current_medications: string[];
  city?: string | null;
  country: string;
  latitude?: number | null;
  longitude?: number | null;
  lab_flags: Record<string, string | number | boolean>;
  is_synthetic: true;
  created_at: string;
  updated_at: string;
}

export interface MeshTerm {
  id: string;
  term: string;
  source?: string;
}

export interface MeshAncestor {
  id: string;
  term: string;
}

export interface MeshMatchedTerm {
  id: string;
  term: string;
  relation: string;
}

export interface MeshExpansionInfo {
  query: string;
  descriptor_ids: string[];
  hierarchy_ids: string[];
  matched_terms: MeshMatchedTerm[];
}

export interface TrialSearchHit {
  nct_id: string;
  brief_title: string;
  overall_status: string;
  phases: string;
  primary_phase: string;
  conditions: string;
  primary_condition: string;
  min_age_years?: number | null;
  max_age_years?: number | null;
  sex: string;
  enrollment_count?: number | null;
  last_update_post_date?: string | null;
  facility: string;
  city?: string | null;
  country: string;
  latitude?: number | null;
  longitude?: number | null;
  distance_km?: number | null;
  distance_band?: string | null;
  fit_score: number;
  score_breakdown: Record<string, number>;
  protocol_eligible?: boolean | null;
  protocol_notes: string[];
  mesh_terms?: MeshTerm[];
  match_type?: "exact" | "mesh_synonym" | "mesh_hierarchy" | "filter" | "none";
  matched_mesh_terms?: string[];
}

export interface TrialDetail {
  nct_id: string;
  brief_title: string;
  official_title?: string | null;
  brief_summary?: string | null;
  arms_interventions_text?: string | null;
  overall_status: string;
  phases: string;
  primary_phase: string;
  conditions: string;
  primary_condition: string;
  mesh_terms?: MeshTerm[];
  mesh_ancestors?: MeshAncestor[];
  eligibility_criteria: string;
  minimum_age_raw?: string | null;
  maximum_age_raw?: string | null;
  min_age_years?: number | null;
  max_age_years?: number | null;
  sex: string;
  healthy_volunteers?: boolean;
  enrollment_count?: number | null;
  last_update_post_date?: string | null;
  ingestion_date?: string;
  sites: {
    id: number;
    site_index?: number;
    facility: string;
    city?: string | null;
    state?: string | null;
    country: string;
    site_status?: string;
    latitude?: number | null;
    longitude?: number | null;
  }[];
  criteria: {
    id: number;
    criterion_type: string;
    criterion_index: number;
    criterion_text: string;
  }[];
}

export interface TrialFilterOptions {
  conditions: string[];
  phases: string[];
  countries: string[];
  distance_bands: string[];
  mesh_categories?: MeshAncestor[];
}

export interface PatientLocationPoint {
  city?: string | null;
  country: string;
  latitude: number;
  longitude: number;
}

export interface TrialMapSitePoint {
  site_id: number;
  nct_id: string;
  brief_title: string;
  primary_condition: string;
  primary_phase: string;
  phases: string;
  facility: string;
  city?: string | null;
  country: string;
  latitude: number;
  longitude: number;
  enrollment_count?: number | null;
  distance_km?: number | null;
  distance_band?: string | null;
  fit_score: number;
  protocol_eligible?: boolean | null;
  protocol_notes: string[];
  match_type?: "exact" | "mesh_synonym" | "mesh_hierarchy" | "filter" | "none";
  matched_mesh_terms?: string[];
}

export interface TrialMapClusterPoint {
  id: string;
  latitude: number;
  longitude: number;
  site_count: number;
  trial_count: number;
  max_fit_score: number;
  eligible_count: number;
  ineligible_count: number;
  sample_location: string;
  bounds: [number, number, number, number];
}

export interface TrialMapSitesResponse {
  mode?: "sites" | "clusters";
  zoom?: number | null;
  cell_deg?: number | null;
  items: TrialMapSitePoint[];
  clusters?: TrialMapClusterPoint[];
  total_matching_sites: number;
  mappable_sites: number;
  missing_coords_count: number;
  truncated: boolean;
  limit: number;
  query_time_ms: number;
  mesh_expansion?: MeshExpansionInfo | null;
  patient_location?: PatientLocationPoint | null;
}

export interface CriterionEvaluation {
  criterion_index: number;
  criterion_type: string;
  criterion_text: string;
  status: "met" | "not_met" | "unknown";
  evaluation_method: "rule" | "llm" | "rule+llm" | string;
  rationale: string;
  missing_lab?: string | null;
  missing_lab_key?: string | null;
  citation: string;
}

export interface ToolTraceEntry {
  step: number;
  tool_name: string;
  inputs: Record<string, unknown>;
  output_summary: string;
  duration_ms: number;
  error?: string | null;
}

export interface ScreeningRun {
  id: number;
  patient_id: number;
  nct_id: string;
  requested_by?: number | null;
  recommendation: string;
  fit_score?: number | null;
  criteria_evaluation: CriterionEvaluation[];
  tool_trace: ToolTraceEntry[];
  citations: { nct_id: string; citation?: string; snippet?: string }[];
  status: string;
  error_message?: string | null;
  duration_ms?: number | null;
  draft_referral_id?: number | null;
  created_at: string;
}

export interface ChatResponse {
  question: string;
  answer: string;
  abstained: boolean;
  citations: {
    nct_id: string;
    section: string;
    chunk_index: number;
    score: number;
    snippet: string;
  }[];
  model_used: string;
  retrieval_time_ms: number;
}

export interface Referral {
  id: number;
  patient_id: number;
  nct_id: string;
  screening_run_id?: number | null;
  status: "DRAFT" | "PENDING_APPROVAL" | "REFERRED" | "REJECTED";
  rationale: string;
  coordinator_notes?: string | null;
  approved_by?: number | null;
  approved_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AuditLogEntry {
  id: number;
  entity_type?: string;
  entity_id?: number;
  action: string;
  old_status?: string | null;
  new_status?: string | null;
  actor_user_id?: number | null;
  actor_email: string;
  notes?: string | null;
  created_at: string;
}

export interface HealthStatus {
  status: string;
  database: string;
  app_name: string;
  environment: string;
}

export interface DQCheck {
  id: number;
  check_name: string;
  passed: boolean;
  failed_count: number;
  total_count: number;
  severity: string;
  details: string;
  checked_at: string;
}

export interface PipelineRun {
  id: number;
  ingestion_date: string;
  status: string;
  trigger_mode?: string;
  since_date?: string | null;
  studies_count: number;
  new_studies_count?: number;
  updated_studies_count?: number;
  unchanged_studies_count?: number;
  chunks_reindexed_count?: number;
  sites_count: number;
  criteria_count: number;
  dq_passed: boolean;
  notes: string;
  completed_at: string;
  dq_checks: DQCheck[];
}

export interface SavedSearchFilters {
  condition?: string;
  phase?: string;
  country?: string;
  distance_band?: string;
  q?: string;
  expand_mesh?: boolean;
}

export interface SavedSearch {
  id: number;
  user_id: number;
  patient_id?: number | null;
  name: string;
  filters: SavedSearchFilters;
  notify_on_change: boolean;
  last_run_at?: string | null;
  last_result_count?: number | null;
  last_new_match_count: number;
  created_at: string;
  updated_at: string;
}

export interface SavedSearchListResponse {
  items: SavedSearch[];
  meta: PaginatedMeta;
}

export interface SavedSearchRunResponse {
  saved_search: SavedSearch;
  items: TrialSearchHit[];
  meta: PaginatedMeta;
  search_time_ms: number;
  new_match_count: number;
}

export interface DashboardSummary {
  total_trials: number;
  recruiting_trials: number;
  total_sites: number;
  total_patients: number;
  total_referrals: number;
  pending_referrals: number;
  approved_referrals: number;
  total_screening_runs: number;
  latest_dq_passed?: boolean | null;
  condition_breakdown: {
    primary_condition: string;
    primary_phase: string;
    country: string;
    trial_count: number;
    site_count: number;
    total_enrollment: number;
  }[];
}
