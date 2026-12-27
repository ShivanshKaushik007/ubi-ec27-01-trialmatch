"""Generate crisp Architecture and ER diagrams (PNG) for README, PPTX, and Runbook."""

from __future__ import annotations

from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt

DOCS_DIR = Path("docs")
DOCS_DIR.mkdir(parents=True, exist_ok=True)


def _box(ax, x, y, w, h, title, body="", fc="#ffffff", ec="#0f766e", tc="#0f172a", lw=1.6, fs=9):
    rect = mpatches.FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.018", facecolor=fc, edgecolor=ec, lw=lw
    )
    ax.add_patch(rect)
    if body:
        ax.text(x + w / 2, y + h * 0.72, title, ha="center", va="center", fontsize=fs, fontweight="bold", color=tc)
        ax.text(x + w / 2, y + h * 0.34, body, ha="center", va="center", fontsize=fs - 1.6, color="#334155")
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=fs, fontweight="bold", color=tc)


def _arrow(ax, x1, y1, x2, y2, color="#475569", lw=1.4):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=color, lw=lw))


def build_architecture_diagram() -> None:
    fig, ax = plt.subplots(figsize=(14, 8.2), dpi=180)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("#f8fafc")

    # Title banner
    ax.text(0.5, 0.96, "TrialMatch — High-Level Architecture (UBI-EC27-01)", ha="center", va="center",
            fontsize=15, fontweight="bold", color="#0f172a")
    ax.text(0.5, 0.925, "Three-Tier Clinical Trial Pre-Screening Assistant · Local Docker Compose + Ollama GPU",
            ha="center", va="center", fontsize=9.5, color="#475569")

    # Tier backgrounds
    _box(ax, 0.03, 0.75, 0.71, 0.14, "", fc="#ecfeff", ec="#0d9488", lw=1.8)
    ax.text(0.045, 0.87, "TIER 1 — PRESENTATION (React 18 + Vite + TypeScript + Recharts)", fontsize=8.5, fontweight="bold", color="#115e59")

    _box(ax, 0.03, 0.50, 0.71, 0.21, "", fc="#eff6ff", ec="#1d4ed8", lw=1.8)
    ax.text(0.045, 0.69, "TIER 2 — APPLICATION (FastAPI + Pydantic v2 + SQLAlchemy + PostgreSQL 16 / pgvector)", fontsize=8.5, fontweight="bold", color="#1e3a8a")

    _box(ax, 0.03, 0.07, 0.71, 0.39, "", fc="#f0fdf4", ec="#15803d", lw=1.8)
    ax.text(0.045, 0.44, "TIER 3 — DATA & AI (Bronze/Silver/Gold Delta + RAG + LangGraph Agent)", fontsize=8.5, fontweight="bold", color="#14532d")

    # DevOps column (right)
    _box(ax, 0.77, 0.07, 0.20, 0.82, "", fc="#fefce8", ec="#b45309", lw=1.8)
    ax.text(0.87, 0.865, "DEVOPS\n(cross-cutting)", ha="center", va="center", fontsize=9, fontweight="bold", color="#92400e")

    # Tier 1 boxes
    _box(ax, 0.045, 0.768, 0.13, 0.082, "Dashboard", "KPIs · Recharts\n7 DQ Checks", fs=8)
    _box(ax, 0.185, 0.768, 0.13, 0.082, "Patients", "Synthetic CRUD\nLab Flags JSON", fs=8)
    _box(ax, 0.325, 0.768, 0.13, 0.082, "Trial Match", "Fit Score · Filters\n35 ms Search", fs=8)
    _box(ax, 0.465, 0.768, 0.13, 0.082, "Eligibility & RAG", "Criteria Table\nTrace + Chat", fs=8)
    _box(ax, 0.605, 0.768, 0.12, 0.082, "Referrals", "Approver Gate\nAudit Trail", fs=8)

    # Tier 2 boxes
    _box(ax, 0.05, 0.525, 0.38, 0.14, "FastAPI REST API (:8000)",
         "POST /auth/login · /patients · GET /trials/search\nPOST /screening/{id}/run · POST /chat\nPATCH /referrals/{id}/approve (RBAC 403)\nJSON Logs + X-Request-ID · Swagger /docs",
         ec="#2563eb", fs=8.3)
    _box(ax, 0.46, 0.525, 0.26, 0.14, "PostgreSQL 16 + pgvector",
         "12 tables + trial_search_view\nCHECK constraints (approval gate)\nHNSW vector(384) index\naudit_log (100% coverage)",
         ec="#1e40af", fs=8.3)

    # Tier 3 boxes
    _box(ax, 0.05, 0.27, 0.67, 0.145, "", fc="#dcfce7", ec="#16a34a", lw=1.2)
    ax.text(0.065, 0.395, "A. Medallion Data Pipeline (Python + pandas + deltalake · optional Databricks notebooks)", fontsize=7.8, fontweight="bold", color="#166534")
    _box(ax, 0.065, 0.29, 0.15, 0.085, "ClinicalTrials.gov", "API v2 (2,443 studies)\n+ 200 synthetic pts", fs=7.5, ec="#15803d")
    _box(ax, 0.235, 0.29, 0.135, 0.085, "Bronze (raw)", "JSON pages by\ningestion_date", fs=7.5, ec="#15803d")
    _box(ax, 0.39, 0.29, 0.145, 0.085, "Silver (clean)", "22,144 sites · 40,785\nbullets · dedup", fs=7.5, ec="#15803d")
    _box(ax, 0.555, 0.29, 0.15, 0.085, "Gold + 7 DQ", "trial_search_view\n7/7 DQ PASSED", fs=7.5, ec="#15803d")

    _box(ax, 0.05, 0.095, 0.32, 0.145, "B. Generative AI — RAG",
         "Criterion-bullet chunking (2,508 chunks)\nall-MiniLM-L6-v2 (384-dim, local CPU)\nMetadata filter + cosine search (pgvector)\nDouble abstention + [NCT | section] cites",
         ec="#0f766e", fs=7.9)
    _box(ax, 0.395, 0.095, 0.325, 0.145, "C. LangGraph Pre-Screening Agent",
         "4 Tools: search_trials · retrieve_criteria\ncompare_profile (rule+LLM) · draft_referral\nmax_steps=8 · timeout=90s · tool_trace\nDrafts PENDING_APPROVAL ONLY",
         ec="#0f766e", fs=7.9)

    # DevOps stack
    for idx, (t, b) in enumerate([
        ("Git & GitHub", "Feature branches\nPR workflow"),
        ("GitHub Actions CI", "ruff · pytest 83.7%\nESLint · tsc · build"),
        ("Docker Compose", "postgres · backend\nfrontend · pipeline"),
        ("Ollama GPU", "qwen2.5:7b (RTX 3050)\n3b reviewer fallback"),
        ("Config & Security", ".env / .env.example\nNo secrets in Git"),
    ]):
        _box(ax, 0.79, 0.69 - idx * 0.145, 0.16, 0.11, t, b, ec="#d97706", fs=7.7)

    # Arrows (cleanly routed outside box headers/labels)
    _arrow(ax, 0.25, 0.75, 0.25, 0.672, color="#0f766e", lw=1.8)
    ax.text(0.26, 0.728, "REST / JSON + JWT", fontsize=7.5, color="#0f766e", fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.15", fc="#f8fafc", ec="none"))
    _arrow(ax, 0.43, 0.605, 0.46, 0.605, color="#1d4ed8")
    _arrow(ax, 0.46, 0.58, 0.43, 0.58, color="#1d4ed8")
    _arrow(ax, 0.635, 0.422, 0.635, 0.520, color="#15803d", lw=1.6)
    ax.text(0.642, 0.478, "Upsert Gold", fontsize=7, color="#15803d", fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.12", fc="#f8fafc", ec="none"))
    _arrow(ax, 0.215, 0.332, 0.235, 0.332, color="#15803d")
    _arrow(ax, 0.37, 0.332, 0.39, 0.332, color="#15803d")
    _arrow(ax, 0.535, 0.332, 0.555, 0.332, color="#15803d")
    # Route RAG & Agent arrows cleanly around left edge (avoid crossing Medallion text)
    ax.annotate("", xy=(0.042, 0.59), xytext=(0.042, 0.17),
                arrowprops=dict(arrowstyle="-|>", color="#0f766e", lw=1.4, connectionstyle="arc3,rad=0.0"))
    ax.text(0.013, 0.41, "RAG /\nAgent", fontsize=6.5, color="#0f766e", fontweight="bold", rotation=90, va="center")
    _arrow(ax, 0.79, 0.31, 0.725, 0.18, color="#b45309", lw=1.4)

    plt.tight_layout(pad=0.3)
    fig.savefig(DOCS_DIR / "architecture.png", bbox_inches="tight", dpi=180)
    plt.close(fig)


def build_er_diagram() -> None:
    fig, ax = plt.subplots(figsize=(13.5, 7.6), dpi=180)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("#ffffff")

    ax.text(0.5, 0.96, "TrialMatch — PostgreSQL 16 + pgvector ER Diagram", ha="center", va="center",
            fontsize=14, fontweight="bold", color="#0f172a")

    tables = [
        (0.03, 0.68, 0.18, 0.21, "users", "PK id\nUQ email\nhashed_password\nrole (standard|approver)\nis_active"),
        (0.03, 0.36, 0.18, 0.25, "patients", "PK id · UQ external_code\nage, sex (CHECK)\ndiagnoses (JSONB)\ncurrent_medications\nlab_flags (JSONB)\nCHECK is_synthetic=TRUE\nFK created_by -> users"),
        (0.03, 0.06, 0.18, 0.22, "audit_log", "PK id\nentity_type, entity_id\naction, old/new_status\nFK actor_user_id -> users\nactor_email, notes\ncreated_at"),
        (0.28, 0.58, 0.20, 0.31, "trials", "PK nct_id (NCT########)\nbrief_title, brief_summary\narms_interventions_text\noverall_status, phases\nprimary_condition\neligibility_criteria\nmin/max_age_years, sex\nlast_update_post_date"),
        (0.28, 0.30, 0.20, 0.21, "trial_sites", "PK id\nFK nct_id -> trials\nfacility, city, country\ncity_norm (GENERATED)\nlatitude, longitude\nUQ(nct,fac,city_norm,cty)"),
        (0.28, 0.06, 0.20, 0.18, "eligibility_criteria", "PK id\nFK nct_id -> trials\ncriterion_type\ncriterion_index\ncriterion_text"),
        (0.54, 0.62, 0.20, 0.27, "screening_runs", "PK id\nFK patient_id -> patients\nFK nct_id -> trials\nrecommendation\ncriteria_evaluation (JSONB)\ntool_trace (JSONB)\ncitations (JSONB)\nstatus, duration_ms"),
        (0.54, 0.30, 0.20, 0.26, "referrals", "PK id\nFK patient_id, nct_id\nFK screening_run_id\nstatus (PENDING|REFERRED|...)\nFK approved_by -> users\napproved_at\nCHECK REFERRED needs approver"),
        (0.54, 0.06, 0.20, 0.18, "criteria_chunks", "PK id · FK nct_id -> trials\nsection, chunk_index\ncondition, phase, age, sex\nchunk_text, content_hash\nembedding vector(384) HNSW"),
        (0.79, 0.62, 0.18, 0.22, "pipeline_runs", "PK id\ningestion_date, status\nstudies_count, sites_count\ncriteria_count\ndq_passed, completed_at"),
        (0.79, 0.33, 0.18, 0.22, "dq_check_results", "PK id\nFK pipeline_run_id\ncheck_name, passed\nfailed_count, total_count\nseverity, details"),
        (0.79, 0.06, 0.18, 0.20, "condition_recruitment\n_summary (Gold)", "PK id\nprimary_condition\nprimary_phase, country\ntrial_count, site_count\ntotal_enrollment"),
    ]
    for x, y, w, h, title, body in tables:
        fc = "#f0fdfa" if "chunks" in title or "Gold" in title else "#f8fafc"
        ec = "#0f766e" if "referrals" in title or "chunks" in title else "#334155"
        _box(ax, x, y, w, h, title, body, fc=fc, ec=ec, fs=7.5)

    # Key relationships
    _arrow(ax, 0.12, 0.68, 0.12, 0.61)
    _arrow(ax, 0.21, 0.49, 0.54, 0.72, color="#0d9488")
    _arrow(ax, 0.21, 0.45, 0.54, 0.43, color="#0d9488")
    _arrow(ax, 0.48, 0.75, 0.54, 0.75, color="#1d4ed8")
    _arrow(ax, 0.38, 0.58, 0.38, 0.51, color="#1d4ed8")
    _arrow(ax, 0.48, 0.65, 0.54, 0.16, color="#0f766e")
    _arrow(ax, 0.64, 0.62, 0.64, 0.56, color="#b45309")
    _arrow(ax, 0.88, 0.62, 0.88, 0.55, color="#15803d")

    ax.text(0.5, 0.015, "Gold SQL View: trial_search_view = trials (RECRUITING) INNER JOIN trial_sites (22,144 rows)",
            ha="center", va="center", fontsize=8.5, fontweight="bold", color="#0f766e")

    plt.tight_layout(pad=0.3)
    fig.savefig(DOCS_DIR / "er_diagram.png", bbox_inches="tight", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    build_architecture_diagram()
    build_er_diagram()
    print("Generated docs/architecture.png and docs/er_diagram.png")
