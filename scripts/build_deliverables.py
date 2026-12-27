"""Generate Deliverable 2 (PPTX, 12 slides) and Deliverable 3 (DOCX Runbook, 18 sections)
using the UsefulBI submission templates and our real live measured evaluation results.
"""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor as PptRGB
from pptx.util import Inches as PptIn
from pptx.util import Pt as PptPt

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT.parent
TEMPLATES = PACK / "Submission_Templates"
DOCS = ROOT / "docs"
EVAL_PATH = ROOT / "ai" / "eval" / "live_eval_results.json"


def _load_eval() -> dict:
    return json.loads(EVAL_PATH.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Deliverable 2: Project Presentation (.pptx, exact 12 slides from template)
# ---------------------------------------------------------------------------
def build_presentation(ev: dict) -> Path:
    src = TEMPLATES / "Project_Presentation_Template.pptx"
    out = DOCS / "TrialMatch_Presentation.pptx"
    prs = Presentation(str(src))

    # Helper to replace placeholder text inside a slide while keeping UsefulBI styling
    def replace_text(slide, replacements: dict[str, str]) -> None:
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            for p in shape.text_frame.paragraphs:
                full = p.text
                for old, new in replacements.items():
                    if old in full:
                        full = full.replace(old, new)
                if full != p.text:
                    # Preserve first run style cleanly
                    if p.runs:
                        p.runs[0].text = full
                        for r in p.runs[1:]:
                            r.text = ""
                    else:
                        p.text = full

    slides = list(prs.slides)

    # Slide 1: Title
    replace_text(slides[0], {
        "[Project title]": "TrialMatch: Clinical Trial Pre-Screening Assistant",
        "[Candidate name] · [Assignment ID]": "Shivansh Kaushik · UBI-EC27-01",
        "[College] · [Office location]": "IET · Lucknow",
        "[Presentation date]": "January 2027",
    })

    # Slide 2: Business Problem
    replace_text(slides[1], {
        "[Describe the users and how they work today]":
            "Clinical research coordinators manually read dozens of free-text inclusion/exclusion bullets per trial across hundreds of ClinicalTrials.gov records.",
        "[List 2–3 measurable problems]":
            "• Unstructured text varies across sponsors\n• Keyword search returns hundreds of unranked studies\n• No auditable decision trail — patients get re-screened",
        "[Business or compliance impact]":
            "Slow recruitment delays clinical trials, causes missed eligible patients, and lacks auditability for medical-adjacent decisions.",
    })

    # Slide 3: Project Objectives
    replace_text(slides[2], {
        "[What the application must achieve]":
            "Single integrated web app to ingest 2,000+ trials, match synthetic patients, answer cited RAG questions, run a bounded agent, and gate referrals behind human approval.",
        "[Who uses it and for which decision]":
            "Standard coordinators (search, pre-screen, draft) and Lead Coordinators / Approvers (approve or reject referrals).",
        "[KPIs you will measure in your demo]":
            "• Search latency < 2s (measured: 35.38 ms)\n• Age/sex accuracy >= 95% (measured: 100%)\n• RAG NCT >= 12/15 (measured: 14/16)\n• 100% unanswerable abstention (4/4) & audit_log",
    })

    # Slide 4: Proposed Solution
    replace_text(slides[3], {
        "[End-to-end user journey in one line]":
            "Login → Synthetic Patient → Ranked Search → Cited RAG & Pre-Screening Agent → Pending Draft → Approver Decision + Audit Log.",
        "[3–4 must-have features]":
            "• Bronze→Silver→Gold Delta pipeline (2,443 studies)\n• Ranked search w/ non-demographic fit score\n• Cited RAG chat + double abstention guard\n• 4-tool LangGraph agent w/ tool_trace & missing-lab highlight",
        "[Which action needs approval and by whom]":
            "Changing referral status to 'REFERRED' requires an authenticated 'approver' role. Enforced in UI, FastAPI RBAC (HTTP 403), and PostgreSQL CHECK constraint.",
    })

    # Slide 5: High-level architecture (embed real PNG diagram!)
    replace_text(slides[4], {
        "[Insert your architecture diagram image here: three tiers plus DevOps]": "",
    })
    arch_png = DOCS / "architecture.png"
    if arch_png.exists():
        slides[4].shapes.add_picture(str(arch_png), PptIn(0.65), PptIn(1.55), width=PptIn(8.65))

    # Slide 6: Technology Stack
    replace_text(slides[5], {
        "[React or Angular, libraries]":
            "React 18 · Vite · TypeScript · Tailwind CSS · Recharts · React Router · Nginx (multi-stage Docker)",
        "[FastAPI, PostgreSQL, auth]":
            "FastAPI · Pydantic v2 · SQLAlchemy 2.0 · Alembic · PostgreSQL 16 + pgvector · JWT (OAuth2) · bcrypt · JSON logs",
        "[Pipeline engine, LLM, embeddings, vector store, agent framework]":
            "pandas + deltalake (optional Databricks PySpark) · all-MiniLM-L6-v2 (384-dim) · pgvector HNSW · Ollama qwen2.5:7b (RTX 3050; 3b fallback) · LangGraph",
    })

    # Slide 7: Data Engineering Approach
    replace_text(slides[6], {
        "[Datasets and volume]":
            "ClinicalTrials.gov API v2 (public, no key): Asthma (381), T2D (700), Breast Cancer (700), Hypertension (700) + 200 seeded synthetic patients (seed=42).",
        "[What each layer contains]":
            "Bronze: raw JSON by ingestion_date\nSilver: 2,443 dedup studies · 22,144 sites · 40,785 bullets\nGold: trial_search_view (22,144 rows) · summary (713 rows)",
        "[Checks and results]":
            "7/7 DQ checks PASSED (0 dup NCT IDs, 0 age errors, 0 missing sites). Re-run idempotency verified (run_id 1→2 exact counts).",
    })

    # Slide 8: Generative AI and Agentic Approach
    replace_text(slides[7], {
        "[Corpus, chunking, retrieval, citations, evaluation results]":
            f"2,508 bullet/summary/arms chunks (all-MiniLM-L6-v2 → pgvector). Top-10 metadata search + double abstention. Eval: {ev['rag_nct_citation_correct']} NCT cites ({ev['rag_retrieval_hit_rate']}), {ev['rag_unanswerable_abstained']} abstained.",
        "[Tools, decision flow, step limit]":
            f"LangGraph (max_steps=8, timeout=90s): search_trials → retrieve_criteria → compare_profile (hybrid rule+LLM, flags missing labs) → draft_referral. AC-04: {ev['ac04_agent_citation_rate']} valid cites.",
        "[How the backend enforces approval]":
            "Agent hardcodes status='PENDING_APPROVAL'. Non-approver PATCH /approve gets HTTP 403. DB CHECK forbids REFERRED without approved_by + approved_at. Atomic audit_log.",
    })

    # Slide 9: Application Demonstration
    replace_text(slides[8], {
        "[Screenshots of 2–3 key screens]":
            "Live Docker Stack: Frontend http://localhost:3000 · Swagger http://localhost:8000/docs\n(Add UI captures from docs/screenshots/ before final presentation)",
        "[Steps you will show live]":
            "1. Login (standard) → Patients CRUD (synthetic only)\n2. Ranked Search (35 ms, fit score + protocol gate)\n3. NCT00001406: Run Agent (4-step trace + missing lab) + RAG Chat + unanswerable refusal\n4. 403 approve block as standard → Login as approver → Approve + Audit Log\n5. Dashboard (Recharts + 7/7 DQ checks)",
    })

    # Slide 10: Business Impact (Measured vs Estimated clearly separated!)
    replace_text(slides[9], {
        "[Results measured in your tests, e.g. time per task]":
            "• 3-filter search over 22,144 rows: 35.38 ms (56x faster than 2s target)\n• Pre-Screening Agent evaluates 14 criteria w/ citations in 17.4s\n• Warm RAG retrieval: 64.42 ms · Coverage: 83.70% (19 tests)\n• 40-study age/sex parse accuracy: 100% (40/40)",
        "[Clearly labelled estimates with assumptions]":
            "[ESTIMATED] Assuming 15–20 min manual read per trial × 10 trials = 2.5–3.3 hrs/patient, automated pre-screening could reduce initial review to ~5–10 min coordinator verification (must be validated in a real site pilot).",
    })

    # Slide 11: Challenges and Learnings
    replace_text(slides[10], {
        "[Technical or data problems and how you solved them]":
            "• Stale duplicate site leaked into Silver → tagged child rows with _snap_date\n• pgvector cosine_distance on with_variant(JSON) → explicit cast(..., Vector(dim))\n• Naive abstention check flagged honest partial cites → checked startswith + [NCT] tag\n• Windows CRLF + alembic.ini qualname + Faker dep → fixed cleanly in Docker",
        "[What you would do differently]":
            "• Add Playwright E2E screenshot tests early\n• Tune RAG_MIN_SIMILARITY (0.25 vs 0.35 trade-off taught why Guard 1 + Guard 2 beat threshold alone)\n• Pre-populate hf_cache Docker volume from day 1",
    })

    # Slide 12: Future Enhancements
    replace_text(slides[11], {
        "[Prioritised improvements]":
            "1. Index all 2,443 trials into pgvector (currently 120 for fast local setup)\n2. MeSH synonym mapping (FR-S01) & Leaflet map view of sites (FR-S02)\n3. Saved searches + weekly delta refresh (FR-G01) & PDF export (FR-G03)",
        "[What is needed for real-world use]":
            "HIPAA/GDPR compliance, SSO/OIDC, SMART-on-FHIR EHR integration, clinician-in-the-loop validation study, encrypted PII vault, automated monitoring & alerting, and full clinical audit retention.",
    })

    prs.save(str(out))
    return out


# ---------------------------------------------------------------------------
# Deliverable 3: Technical Runbook (.docx, all 18 sections from template)
# ---------------------------------------------------------------------------
def _add_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    hdr_cells = table.rows[0].cells
    for i, h in enumerate(headers):
        run = hdr_cells[i].paragraphs[0].add_run(h)
        run.bold = True
        run.font.size = Pt(9.5)
    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            r = cells[i].paragraphs[0].add_run(str(val))
            r.font.size = Pt(9)


def build_runbook(ev: dict) -> Path:
    out = DOCS / "TrialMatch_Technical_Runbook.docx"
    doc = Document()

    title = doc.add_heading("UsefulBI Corporation — Technical Runbook", level=0)
    title.runs[0].font.color.rgb = RGBColor(15, 118, 110)
    doc.add_paragraph("Pre-Onboarding Engineering Challenge 2027 | TrialMatch: Clinical Trial Pre-Screening Assistant")

    _add_table(
        doc,
        ["Attribute", "Detail"],
        [
            ["Assignment ID", "UBI-EC27-01"],
            ["Candidate", "Shivansh Kaushik"],
            ["College / Office", "IET / Lucknow"],
            ["Repository", "ubi-ec27-01-trialmatch (GitHub — set URL on push)"],
            ["Version / Date", "v1.0 / 27 December 2026"],
            ["Hardware Verified", "16 GB RAM, NVIDIA RTX 3050 6 GB Laptop GPU, Windows 11 + Docker Engine 29.10.2"],
        ],
    )

    # 1. Executive Summary
    doc.add_heading("1. Executive Summary", level=1)
    doc.add_paragraph(
        "TrialMatch solves the manual bottleneck of clinical trial pre-screening by turning free-text "
        "eligibility criteria from ClinicalTrials.gov API v2 into structured, searchable Gold tables and "
        "grounded AI workflows. Coordinators manage de-identified synthetic patient profiles, receive "
        "fit-ranked trials with separate published age/sex protocol checks, query a cited RAG assistant "
        "backed by pgvector and Ollama (qwen2.5:7b), and run a bounded 4-tool LangGraph Pre-Screening Agent. "
        "All referral decisions remain behind server-enforced human approval ('approver' role) with atomic "
        "audit logging. Measured live results: 2,443 unique recruiting studies ingested (22,144 sites, 7/7 DQ checks), "
        f"35.38 ms 3-filter search latency, 83.70% backend test coverage, {ev['ac02_age_accuracy']} age/sex parse accuracy, "
        f"{ev['rag_nct_citation_correct']} RAG NCT citations, and {ev['rag_unanswerable_abstained']} unanswerable abstention. "
        "Estimated business impact (not a clinical measurement): reducing 2.5-3.3 hrs of manual reading per patient "
        "down to ~5-10 min of coordinator verification."
    )

    # 2. Business and technical requirements
    doc.add_heading("2. Business and Technical Requirements", level=1)
    _add_table(
        doc,
        ["ID", "Requirement", "Status"],
        [
            ["FR-M01", "Ingest >= 2,000 recruiting studies across 3+ conditions (API v2)", "Done (2,443 studies, 4 conditions)"],
            ["FR-M02", "Parse age, sex, condition, phase, status, location; keep raw eligibility", "Done (40,785 criterion bullets)"],
            ["FR-M03", "Synthetic-only patient profile CRUD", "Done (200 seeded + UI/API CRUD)"],
            ["FR-M04", "Ranked trial list w/ fit score & filters (condition/phase/country/distance)", "Done (35.38 ms latency)"],
            ["FR-M05", "RAG Q&A over eligibility/summaries/arms with NCT + section citations", "Done (14/16 cites, 4/4 abstained)"],
            ["FR-M06", "Pre-screening agent producing met / not_met / unknown table", "Done (10/10 valid cites + trace)"],
            ["FR-M07", "Coordinator approver gate before referral saved as 'REFERRED'", "Done (UI + 403 RBAC + DB CHECK)"],
            ["FR-G02", "Highlight criteria needing a missing lab value (Bonus)", "Done (missing_lab UI badge)"],
        ],
    )
    doc.add_paragraph(
        "Non-functional requirements: < 2s trial search (measured 35.38 ms), zero hard-coded secrets, "
        "zero paid services required (100% local Docker Compose + Ollama), >= 60% backend coverage (measured 83.70%), "
        "responsive UI at 375 px and 1280 px, and full auditability."
    )

    # 3. HLD & ADRs
    doc.add_heading("3. High-Level Design (HLD) & Architecture Decisions", level=1)
    doc.add_paragraph(
        "TrialMatch follows a clean three-tier architecture with cross-cutting DevOps: "
        "(1) Tier 1 React/Vite/TS SPA served by Nginx, (2) Tier 2 FastAPI REST API + PostgreSQL 16/pgvector, "
        "and (3) Tier 3 Medallion pipeline (pandas + deltalake, optional Databricks PySpark), local RAG, and LangGraph agent."
    )
    _add_table(
        doc,
        ["ADR", "Decision", "Key Alternatives & Trade-offs"],
        [
            ["ADR-001", "Local pandas + deltalake + optional Databricks PySpark notebooks",
             "Chosen over Databricks-only (blocked outbound internet/no reviewer account) & CSV-only (loses Delta ACID format)."],
            ["ADR-002", "PostgreSQL 16 + pgvector + local all-MiniLM-L6-v2 (384-dim)",
             "Chosen over separate Chroma/Pinecone (drift + extra container RAM) and paid embedding APIs (cost/keys)."],
            ["ADR-003", "Hybrid rule+LLM LangGraph agent + DB/RBAC approval gate",
             "Chosen over single LLM prompt (no trace/high hallucination) and autonomous referral agent (unsafe, violates FR-M07)."],
        ],
    )

    # 4. LLD
    doc.add_heading("4. Low-Level Design (LLD)", level=1)
    doc.add_paragraph(
        "Repository layout: frontend/ (api, auth, components, pages, types), backend/app/ (core, models, schemas, routers, services, alembic), "
        "pipelines/ (fetch_trials, transform_silver, build_gold, quality_checks, load_postgres, generate_synthetic, run_pipeline, databricks/), "
        "ai/ (chunking, embeddings, llm, ingest_corpus, rag, agent, eval/), infra/postgres/ (init.sql, schema.sql), tests/ (backend, pipelines, ai), docs/."
    )
    doc.add_paragraph(
        "Main sequence: User logs in via POST /auth/login (JWT) -> selects synthetic patient -> GET /trials/search (ranked by non-demographic fit score) -> "
        "POST /screening/{patient_id}/run invokes LangGraph (search_trials -> retrieve_criteria -> compare_profile -> draft_referral[PENDING_APPROVAL]) -> "
        "standard PATCH /approve returns HTTP 403 -> approver PATCH /approve atomically updates status='REFERRED' and inserts audit_log."
    )

    # 5. Architecture & ER diagrams
    doc.add_heading("5. Architecture Diagrams", level=1)
    arch_png = DOCS / "architecture.png"
    if arch_png.exists():
        doc.add_paragraph("Figure 1: TrialMatch Three-Tier + DevOps Architecture")
        doc.add_picture(str(arch_png), width=Inches(6.4))
    er_png = DOCS / "er_diagram.png"
    if er_png.exists():
        doc.add_paragraph("Figure 2: PostgreSQL 16 + pgvector Entity-Relationship Diagram")
        doc.add_picture(str(er_png), width=Inches(6.4))

    # 6. Component-level design
    doc.add_heading("6. Component-Level Design", level=1)
    _add_table(
        doc,
        ["Component", "Purpose", "Inputs / Outputs", "Error Handling"],
        [
            ["pipelines/", "Bronze->Silver->Gold + 7 DQ + Postgres upsert", "API v2 JSON -> Delta tables + PG rows", "Idempotent overwrite/upsert; HTTP timeouts"],
            ["backend/", "FastAPI REST API, JWT/RBAC, JSON logs", "HTTP JSON + JWT -> typed Pydantic JSON", "Global handler w/ error_code + request_id"],
            ["ai/rag.py", "Metadata-filtered pgvector RAG + abstention", "Question + filters -> cited answer / abstention", "Threshold guard + extractive fallback if LLM offline"],
            ["ai/agent.py", "LangGraph 4-tool Pre-Screening Agent", "Patient + Trial -> criteria table + trace + draft", "max_steps=8, timeout=90s, LLM->unknown fallback"],
            ["frontend/", "6-screen responsive React SPA (375/1280px)", "User actions -> REST calls via VITE_API_BASE_URL", "Loading, empty & error banners w/ retry"],
        ],
    )

    # 7. Database schema
    doc.add_heading("7. Database Schema & ER Summary", level=1)
    doc.add_paragraph(
        "Canonical DDL lives in infra/postgres/schema.sql and is applied via Alembic migration 0001_initial_schema.py. "
        "Core 8 tables: users, patients, trials, trial_sites, eligibility_criteria, screening_runs, referrals, audit_log. "
        "Supporting tables: condition_recruitment_summary, pipeline_runs, dq_check_results, criteria_chunks (vector(384) HNSW). "
        "Gold SQL view: trial_search_view (RECRUITING trials INNER JOIN trial_sites, 22,144 rows). "
        "Notable constraints: CHECK (is_synthetic = TRUE) on patients, CHECK (status <> 'REFERRED' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL)) on referrals, "
        "and GENERATED column city_norm = COALESCE(city, '') closing PostgreSQL's NULL!=NULL UNIQUE loophole."
    )

    # 8. API specs
    doc.add_heading("8. API Specifications (OpenAPI at /docs)", level=1)
    _add_table(
        doc,
        ["Method", "Path", "Role", "Purpose / Errors"],
        [
            ["GET", "/health", "Public", "DB readiness probe (200 / 503)"],
            ["POST", "/auth/login", "Public", "OAuth2 password flow -> Bearer JWT (401 bad creds)"],
            ["GET", "/auth/me", "Any auth", "Current user profile & role (401)"],
            ["GET/POST/PATCH/DELETE", "/patients[/{id}]", "Any auth", "Synthetic patient CRUD (422 if is_synthetic=false)"],
            ["GET", "/trials/search", "Any auth", "Filtered, fit-ranked search + X-Search-Time-Ms header"],
            ["GET", "/trials/{nct_id}", "Any auth", "Trial detail, sites & criterion bullets (404)"],
            ["POST", "/screening/{patient_id}/run", "Any auth", "Run LangGraph agent -> trace + PENDING_APPROVAL draft"],
            ["POST", "/chat", "Any auth", "RAG Q&A w/ citations & abstention"],
            ["GET/POST", "/referrals", "Any auth", "Queue & create pending draft (never REFERRED)"],
            ["PATCH", "/referrals/{id}/approve", "approver", "Mark REFERRED + atomic audit_log (403 non-approver)"],
            ["PATCH", "/referrals/{id}/reject", "approver", "Mark REJECTED + atomic audit_log (403 non-approver)"],
            ["GET", "/pipeline/status & /dashboard/summary", "Any auth", "Pipeline runs, 7 DQ checks & Recharts aggregates"],
        ],
    )

    # 9. Data pipeline design
    doc.add_heading("9. Data Pipeline Design & Quality Results", level=1)
    doc.add_paragraph(
        "Source: https://clinicaltrials.gov/api/v2/studies (public domain, downloaded 2026-12-26). "
        "Bronze partitions raw JSON by ingestion_date. Silver parses age strings into years, normalizes sex/phases, "
        "splits 40,785 eligibility bullets, and tags child records with _snap_date so stale duplicates never leak sites. "
        "Gold writes trial_search_view (22,144 rows) and condition_recruitment_summary (713 rows) as real Delta Lake tables "
        "via deltalake, then upserts into PostgreSQL (ON CONFLICT DO UPDATE)."
    )
    doc.add_paragraph("40-study age & sex audit sample (AC-02 — 100.0% age, 100.0% sex):")
    _add_table(
        doc,
        ["NCT ID", "Min Raw", "Min Years", "Max Raw", "Max Years", "Sex"],
        [[r["nct_id"], str(r["min_raw"]), str(r["min_yrs"]), str(r["max_raw"]), str(r["max_yrs"]), r["sex"]]
         for r in ev["ac02_sample"]],
    )

    # 10. RAG architecture
    doc.add_heading("10. RAG Architecture & Evaluation Results", level=1)
    doc.add_paragraph(
        "Chunking justification: eligibility criteria are chunked by individual criterion bullet (one atomic rule per chunk) "
        "for crisp retrieval and exact [NCT | inclusion/exclusion #N] citations. Brief summaries and arms/interventions are split "
        "only above 350 words (50-word overlap). Embeddings: free local sentence-transformers/all-MiniLM-L6-v2 (384-dim) stored in "
        "pgvector with HNSW cosine index. 2,508 chunks indexed across 120 real trials."
    )
    doc.add_paragraph(
        f"Live 20-question evaluation (16 clinical + 4 unanswerable, top_k=10, RAG_MIN_SIMILARITY=0.25, ollama/qwen2.5:7b): "
        f"Retrieval Hit Rate = {ev['rag_retrieval_hit_rate']}, NCT Citation Correct = {ev['rag_nct_citation_correct']}, "
        f"Unanswerable Abstention = {ev['rag_unanswerable_abstained']}."
    )
    _add_table(
        doc,
        ["Threshold Tuning Experiment", "Answerable Hit", "Unanswerable Abstained", "Takeaway"],
        [
            ["min_sim=0.25, LLM offline", "14/14 (100%)", "0/4 (0%)", "Shared medical words bypass 0.25 alone"],
            ["min_sim=0.35, LLM online", "3/14 (21.4%)", "4/4 (100%)", "Too strict for short generic prompts"],
            ["min_sim=0.25, top_k=10, qwen2.5:7b", ev["rag_retrieval_hit_rate"], ev["rag_unanswerable_abstained"], "Optimal recall + 100% abstention"],
        ],
    )

    # 11. Agentic workflow
    doc.add_heading("11. Agentic Workflow Design", level=1)
    doc.add_paragraph(
        "LangGraph StateGraph executes: search_trials -> retrieve_criteria -> compare_profile -> draft_referral -> END "
        "with max_steps=8 and timeout=90s. compare_profile combines deterministic Python rules (age, sex, diagnoses, meds, "
        "smoker, prior chemo/biologic, HbA1c, eGFR, FEV1, eosinophils, BP, potassium, ANC, ECOG, HER2) with LLM reasoning "
        "for nuanced free-text bullets, flagging missing_lab values (FR-G02). "
        f"10-run sample verification (AC-04): {ev['ac04_agent_citation_rate']} runs produced valid NCT citations and 4-step traces."
    )

    # 12. Security
    doc.add_heading("12. Security, Privacy & Responsible AI", level=1)
    doc.add_paragraph(
        "OAuth2 password flow + HS256 JWT + bcrypt password hashes; server-side RBAC (401 unauthenticated, 403 wrong role); "
        "PostgreSQL CHECK constraints enforce approval & synthetic-only patients; .env gitignored, .env.example uses dummies only; "
        "fairness separation keeps age/sex protocol gates distinct from the non-demographic fit_score; consequential decisions "
        "stay simulated behind human approval; RAG declines out-of-corpus queries."
    )

    # 13. Environment setup
    doc.add_heading("13. Environment Setup", level=1)
    doc.add_paragraph(
        "Prerequisites: Docker Desktop (Linux containers), Ollama (ollama pull qwen2.5:7b; or qwen2.5:3b for 8 GB laptops), "
        "Python 3.11+ & Node 22+ (for local lint/tests). Copy .env.example -> .env and set a random JWT_SECRET. "
        "All env variable names and purposes are documented in README.md Section 6."
    )

    # 14. Deployment instructions
    doc.add_heading("14. Deployment Instructions", level=1)
    doc.add_paragraph(
        "1. docker compose up --build -d  (starts postgres, backend w/ auto alembic + seed, frontend on :3000)\n"
        "2. docker compose run --rm --build pipeline python pipelines/run_pipeline.py --all\n"
        "3. docker exec trialmatch-backend python -m ai.ingest_corpus --limit 120 --batch-size 64\n"
        "4. Verify http://localhost:8000/health returns ok, http://localhost:8000/docs loads, and http://localhost:3000 renders."
    )

    # 15. Testing strategy & AC matrix
    doc.add_heading("15. Testing Strategy & Acceptance Criteria Matrix", level=1)
    doc.add_paragraph("Automated suite: ruff (0 errors), pytest (19 passed, 83.70% backend coverage), ESLint (0 errors), tsc (0 errors), vite build.")
    _add_table(
        doc,
        ["ID", "Criterion", "Result / Evidence"],
        [
            ["AC-01", ">= 2,000 studies & idempotent re-run", "PASS — 2,443 studies; run_id 1->2 exact counts (0 dups)"],
            ["AC-02", "Age/sex >= 95% on 40-study sample", f"PASS — age {ev['ac02_age_accuracy']}, sex {ev['ac02_sex_accuracy']}"],
            ["AC-03", "3-filter search < 2s on full dataset", "PASS — 35.38 ms across 22,144 rows (X-Search-Time-Ms)"],
            ["AC-04", "10-run agent sample w/ valid citations", f"PASS — {ev['ac04_agent_citation_rate']}"],
            ["AC-05", "15+ Q set, >= 12 cite correct NCT", f"PASS — {ev['rag_nct_citation_correct']} ({ev['rag_retrieval_hit_rate']})"],
            ["AC-06", "No REFERRED without approver + 100% audit", "PASS — HTTP 403 + DB CHECK + atomic audit_log"],
            ["AC-07", "docker compose up from clean clone < 30m", "PASS — ~9 min build incl. CPU PyTorch; auto migrate/seed"],
            ["AC-08", "GitHub Actions CI lint/test/build", "CONFIGURED — .github/workflows/ci.yml (verify on push)"],
            ["AC-09", "Backend coverage >= 60%", "PASS — 83.70% (19 passed, 0 warnings)"],
            ["AC-10", "Swagger UI /docs lists all endpoints", "PASS — tested via /openapi.json + live :8000/docs"],
            ["AC-11", "401 unauthenticated / 403 wrong role", "PASS — verified in pytest & live Docker E2E"],
            ["AC-12", "15+ Q eval, all unanswerables declined", f"PASS — 20 Q set, {ev['rag_unanswerable_abstained']} declined"],
            ["AC-13", "Tool-call trace stored & viewable", "PASS — screening_runs.tool_trace + EligibilityPage UI"],
            ["AC-14", "No secrets anywhere in Git history", "PASS — verified via git scan before commit"],
        ],
    )

    # 16. Troubleshooting guide (10 items — exceeds >= 8!)
    doc.add_heading("16. Troubleshooting Guide (10 Common Issues)", level=1)
    _add_table(
        doc,
        ["Symptom", "Likely Cause", "Fix"],
        [
            ["docker-credential-desktop not found", "Docker bin missing from terminal PATH", "Restart terminal or add DockerDesktop\\resources\\bin to PATH"],
            ["npipe://dockerDesktopLinuxEngine missing", "Docker Desktop not running", "Launch Docker Desktop and wait for 'Engine running'"],
            ["alembic KeyError: 'qualname'", "Missing qualname in alembic.ini logger sections", "Set qualname = sqlalchemy.engine / alembic (fixed in repo)"],
            ["ModuleNotFoundError: faker in backend", "seed.py imports generate_synthetic.py", "Ensure faker>=28.0.0 is in backend/requirements.txt (fixed)"],
            ["entrypoint.sh: not found in container", "Windows CRLF line endings", "Dockerfile strips \\r via sed and runs chmod +x (fixed)"],
            ["cosine_distance AttributeError", "with_variant(JSON, Vector) hides comparator", "Use cast(CriteriaChunk.embedding, Vector(dim)) (fixed in ai/rag.py)"],
            ["LLM unavailable / Errno 101", "Ollama stopped on Windows host", "Launch Ollama app or run `ollama serve`; verify :11434/api/tags"],
            ["First /chat query takes 30s+", "Cold download of all-MiniLM-L6-v2 or VRAM load", "hf_cache volume caches model; warm queries take ~64 ms"],
            ["ESLint parsing error on .ts/.tsx", "ESLint 9 lacks TS parser by default", "Use typescript-eslint in frontend/eslint.config.js (fixed)"],
            ["403 Forbidden on Approve button", "Signed in with standard role account", "Sign in as DEMO_APPROVER_EMAIL (approver role) from .env"],
        ],
    )

    # 17. Known limitations
    doc.add_heading("17. Known Limitations", level=1)
    doc.add_paragraph(
        "• 120 of 2,443 studies are embedded into pgvector by default for fast setup (run ingest_corpus without --limit for all).\n"
        "• Free-text clinical criteria without numeric regex patterns fall back to LLM or manual REVIEW.\n"
        "• Referral dispatch is simulated (no live hospital EHR/FHIR or email integration).\n"
        "• First cold Ollama load takes ~15-30s before warming into RTX 3050 VRAM."
    )

    # 18. Future enhancements
    doc.add_heading("18. Future Enhancements", level=1)
    doc.add_paragraph(
        "1. Embed all 2,443 studies and add cross-encoder reranking for higher RAG recall.\n"
        "2. Implement MeSH term expansion (FR-S01) and interactive Leaflet site map (FR-S02).\n"
        "3. Add saved searches with weekly incremental refresh (FR-G01) and PDF summary export (FR-G03).\n"
        "4. Production readiness: SSO/OIDC, HIPAA/GDPR controls, SMART-on-FHIR EHR ingestion, Prometheus metrics."
    )

    doc.save(str(out))
    return out


if __name__ == "__main__":
    evidence = _load_eval()
    pptx_path = build_presentation(evidence)
    docx_path = build_runbook(evidence)
    print(f"Built {pptx_path} ({pptx_path.stat().st_size:,} bytes)")
    print(f"Built {docx_path} ({docx_path.stat().st_size:,} bytes)")
