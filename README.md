# TrialMatch: Clinical Trial Pre-Screening Assistant

> UsefulBI Pre-Onboarding Engineering Challenge 2027 · Assignment ID: `UBI-EC27-01` · Candidate: `Shivansh Kaushik` (IET, Lucknow)

## 1. Overview
Clinical research coordinators manually read dozens of unstructured inclusion and exclusion bullets across hundreds of ClinicalTrials.gov studies, making pre-screening slow, inconsistent, and difficult to audit. **TrialMatch** automates ingestion of recruiting trials into a Bronze → Silver → Gold pipeline, lets coordinators manage **synthetic-only** patient profiles, ranks matching trials with a transparent non-demographic fit score, answers questions with `[NCT | section]` citations via RAG, and runs a bounded 4-tool LangGraph Pre-Screening Agent whose draft referrals require explicit **`approver`-role human approval** before becoming `REFERRED`.

## 2. Architecture
![TrialMatch Architecture](docs/architecture.png)

| Tier | Technology | Folder |
|---|---|---|
| Presentation | React 18, Vite, TypeScript, Tailwind CSS, Recharts, Nginx | `frontend/` |
| Application | FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, JWT/RBAC, PostgreSQL 16 | `backend/` |
| Data & AI | Python, `pandas`, `deltalake` (plus optional Databricks PySpark), `all-MiniLM-L6-v2`, `pgvector`, Ollama (`qwen2.5:7b`), LangGraph | `pipelines/`, `ai/` |
| DevOps | Docker, Docker Compose, GitHub Actions CI, Ruff, ESLint, `pytest-cov` | `infra/`, `.github/workflows/` |

**Architecture Decision Records (ADRs):**
- [ADR-001: Local-First Bronze/Silver/Gold Delta Pipeline + Optional Databricks Notebooks](docs/adrs/ADR-001-local-first-pipeline.md)
- [ADR-002: PostgreSQL + `pgvector` and Local `all-MiniLM-L6-v2` Embeddings for RAG](docs/adrs/ADR-002-pgvector-and-local-embeddings.md)
- [ADR-003: Hybrid Rule+LLM Pre-Screening Agent with Server-Enforced Human Approval](docs/adrs/ADR-003-human-approval-and-hybrid-agent.md)

## 3. Features
- [x] **FR-M01** – Ingest ≥ 2,000 recruiting studies across 4 conditions (**Asthma, Type 2 Diabetes, Breast Cancer, Hypertension**) from ClinicalTrials.gov API v2 (**2,443 unique studies, 22,144 sites**).
- [x] **FR-M02** – Parse `minimumAge`/`maximumAge` into years, normalize `sex`/`phases`/`status`, flatten sites, preserve raw eligibility text, and split **40,785 criterion bullets**.
- [x] **FR-M03** – Synthetic-only patient profile CRUD (enforced by Pydantic `Literal[True]` and PostgreSQL `CHECK (is_synthetic = TRUE)`).
- [x] **FR-M04** – Ranked trial match list with non-demographic fit score (0–100), separate age/sex protocol gate check, Haversine distance bands, and filters (**35.38 ms** across 22,144 rows).
- [x] **FR-M05** – Cited RAG Q&A over eligibility criteria, brief summaries, and arms/interventions with double abstention guard (`"Not found in the available sources."`).
- [x] **FR-M06** – LangGraph Pre-Screening Agent (`search_trials`, `retrieve_criteria`, `compare_profile`, `draft_referral`) producing a `met`/`not_met`/`unknown` table with citations and saved `tool_trace`.
- [x] **FR-M07** – Human approval gate enforced in UI, FastAPI RBAC (`HTTP 403` for non-approvers), PostgreSQL `CHECK` constraint, and atomic `audit_log`.
- [x] **FR-G02** *(Bonus Good-to-Have)* – Highlights criteria needing a lab value missing from the patient profile (`missing_lab` badge in UI).

## 4. Datasets
| Dataset | Source URL | Licence | Downloaded on | Volume |
|---|---|---|---|---|
| ClinicalTrials.gov API v2 (`studies`) | https://clinicaltrials.gov/api/v2/studies | Public Domain (U.S. National Library of Medicine, no API key required) | `2026-12-26` | `2,443` unique recruiting studies, `22,144` sites, `40,785` criterion bullets (raw JSON not committed; small offline sample in `pipelines/data_sample/sample_studies.json`) |
| Synthetic patient profiles | Generated locally via `pipelines/generate_synthetic.py` | Synthetic (zero real patient data) | Seeded on container startup | `200` profiles (`--seed 42`) |

Reproduce synthetic patients: `python -m pipelines.generate_synthetic --count 200 --seed 42`

## 5. Prerequisites
- **Docker Desktop** (Linux containers) with Docker Compose v2
- **Ollama** running on host with model `qwen2.5:7b` (`ollama pull qwen2.5:7b`, recommended for 16 GB RAM + RTX 3050 6 GB GPU) — or lightweight fallback `qwen2.5:3b` for 8 GB RAM laptops (`AC-07`)
- Optional: Databricks Free Edition account to run `pipelines/databricks/trialmatch_medallion_pipeline.py`

## 6. Configuration
Copy `.env.example` to `.env` and set local values. **Never commit `.env`.**

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL + `pgvector` SQLAlchemy connection string |
| `JWT_SECRET` | Random secret key for signing Bearer JWTs |
| `DEMO_COORDINATOR_EMAIL` / `DEMO_COORDINATOR_PASSWORD` | Seeded `standard` role demo account |
| `DEMO_APPROVER_EMAIL` / `DEMO_APPROVER_PASSWORD` | Seeded `approver` role demo account |
| `VITE_API_BASE_URL` | Backend base URL injected into React frontend (never hard-coded) |
| `LLM_PROVIDER` / `LLM_MODEL` | `ollama` / `qwen2.5:7b` default (`qwen2.5:3b` fallback; optional `openai_compat` or `gemini`) |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` (384-dim, free & local) |
| `RAG_TOP_K` / `RAG_MIN_SIMILARITY` | `10` / `0.25` (tuned via live 20-question evaluation) |

## 7. Run locally
```bash
# 1) Copy env template (replace JWT_SECRET with a random string)
cp .env.example .env

# 2) Ensure Ollama model is pulled on host
ollama pull qwen2.5:7b

# 3) Build and start PostgreSQL (pgvector), FastAPI backend (auto-migrates & seeds), and React frontend
docker compose up --build -d
# Frontend: http://localhost:3000  ·  API Swagger UI: http://localhost:8000/docs

# 4) Ingest ClinicalTrials.gov data -> Bronze/Silver/Gold Delta tables -> 7 DQ checks -> PostgreSQL
docker compose run --rm --build pipeline python pipelines/run_pipeline.py --all

# 5) Chunk & embed studies into pgvector (120 trials ~ 1 min on CPU)
docker exec trialmatch-backend python -m ai.ingest_corpus --limit 120 --batch-size 64
```

*Offline demo mode (no internet needed):* replace step 4 with `python pipelines/run_pipeline.py --sample --load-db`.

## 8. Tests and CI
```bash
# Backend, pipeline, and AI unit/integration tests + coverage gate (>= 60%, AC-09)
ruff check backend pipelines ai tests
pytest --cov=backend/app --cov-fail-under=60

# Frontend lint, typecheck, and build
cd frontend && npm run lint && npm run typecheck && npm run build
```
**Latest measured results:**
- Ruff lint: **0 errors**
- Pytest: **19 passed, 0 warnings** · Backend line coverage: **`83.70%`** (target ≥ 60%)
- Frontend: ESLint **0 errors**, `tsc --noEmit` **0 errors**, Vite build clean
- CI: `.github/workflows/ci.yml` runs lint, pytest + coverage, frontend checks, Docker builds for all 3 images, and a secret-hygiene check on every push and pull request.

## 9. Deployment
- **Local Docker Compose (`AC-07`):** Verified on Windows + Docker Engine `29.10.2` (CPU-only PyTorch keeps `backend` image lean for 8 GB RAM laptops; `hf_cache` volume caches `all-MiniLM-L6-v2` across restarts).
- **Optional Cloud Deployment:** Any container host (AWS ECS/Lightsail/EC2 Free Plan + RDS PostgreSQL w/ `pgvector`) can deploy the same 3 Dockerfiles with managed secrets via environment variables. No paid cloud service is required.

## 10. RAG & Agent Evaluation Results (Live Measured)
Measured via `python -m ai.eval.run_live_evidence` against PostgreSQL `pgvector` (`2,508` real indexed chunks) + Ollama **`qwen2.5:7b`** (full log in [`ai/eval/live_eval_results.json`](ai/eval/live_eval_results.json)):

| Metric | Result | Target |
|---|---|---|
| Questions (unanswerable) | `20 (4)` | ≥ 15 (≥ 3) |
| Retrieval hit rate @10 (`AC-05`) | **`14/16 (87.5%)`** | ≥ 12/15 |
| Correct NCT citations (`AC-05`) | **`14/16`** | ≥ 12/15 |
| Unanswerable abstention (`AC-12`) | **`4/4 (100.0%)`** | 100% |
| Agent valid citations (`AC-04`) | **`10/10 (100%)`** | 100% |
| 40-study age / sex audit (`AC-02`) | **`40/40 (100%)` / `40/40 (100%)`** | ≥ 95% |
| Trial search latency, 3 filters (`AC-03`) | **`35.38 ms`** (22,144 rows) | < 2,000 ms |

## 11. Screenshots & Deliverables
- Architecture Diagram: `docs/architecture.png`
- ER Diagram: `docs/er_diagram.png`
- Presentation Deck (12 slides): `docs/TrialMatch_Presentation.pptx`
- Technical Runbook (18 sections): `docs/TrialMatch_Technical_Runbook.docx`
- UI Screenshots folder: `docs/screenshots/` *(add captured browser screenshots here before final upload)*

## 12. Acknowledgements and AI Assistance
- **Public data & libraries:** ClinicalTrials.gov API v2 (U.S. National Library of Medicine), FastAPI, SQLAlchemy, Alembic, PostgreSQL, `pgvector`, `deltalake` (`delta-rs`), `sentence-transformers` (`all-MiniLM-L6-v2`), Ollama (`qwen2.5:7b`), LangGraph, React, Vite, Tailwind CSS, Recharts.
- **AI coding assistance disclosure (per Student Guidelines Section 4):** Google Antigravity AI assistant was used for step-by-step scaffolding, debugging, documentation drafting, and interactive architecture walkthroughs. All code, pipeline outputs, live Docker execution, tests, and evaluation results were reviewed and verified locally.

## 13. Known Limitations
- Only `120` of `2,443` studies are embedded into `pgvector` by default for fast local setup; run `ai.ingest_corpus` without `--limit` to embed all studies.
- First cold query after starting Ollama loads `qwen2.5:7b` into VRAM (~15–30s); warm queries respond much faster.
- Structured rule parsing in `compare_profile` covers common lab patterns (HbA1c, eGFR, FEV1, eosinophils, BP, potassium, ANC, ECOG, HER2); nuanced free-text criteria fall back to LLM or coordinator `REVIEW`.
- No real EHR/FHIR integration or external email/SMS referral dispatch (simulated inside the app for privacy & safety).
- No MeSH synonym mapping (`FR-S01`) or interactive map widget (`FR-S02`) yet — site coordinates are already stored map-ready for future enhancement.
