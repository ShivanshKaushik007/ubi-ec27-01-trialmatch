"""Pre-Screening Agent built with LangGraph (FR-M06, FR-M07, AC-04, AC-06, AC-13).

Workflow graph (bounded by max_steps=8 and timeout=90s):
  START -> search_trials -> retrieve_criteria -> compare_all_criteria -> draft_referral -> END

Why hybrid rule + LLM inside `compare_profile`?
- Numeric/structured clinical rules (age, sex, diagnoses, HbA1c, eGFR, FEV1, smoker,
  prior chemo/biologic, BP, potassium, ANC, ECOG, HER2) are checked deterministically
  in Python -> 100% reproducible, zero hallucination, and immediately flags missing labs (FR-G02).
- Free-text criteria not decided by rules are handed to the configured LLM (Ollama qwen2.5:7b
  or optional hosted free-tier API) grounded strictly in that criterion's text.

Safety guarantee (AC-06):
- `draft_referral` ALWAYS sets status = 'PENDING_APPROVAL'. It can NEVER set 'REFERRED'.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any, TypedDict

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.llm import LLMClientError, generate_text
from backend.app.models.entities import (
    CriteriaChunk,
    EligibilityCriterion,
    Patient,
    Referral,
    Trial,
)
from backend.app.services.trial_search import search_trials as sql_search_trials

logger = logging.getLogger(__name__)

# Maps common lab regex phrases in ClinicalTrials.gov criteria -> patient.lab_flags key + friendly name
_LAB_RULES: list[tuple[str, str, str]] = [
    (r"hba1c", "hba1c_pct", "HbA1c (%)"),
    (r"fasting\s+(?:plasma\s+|blood\s+)?glucose|\bfpg\b", "fasting_glucose_mg_dl", "Fasting glucose (mg/dL)"),
    (r"egfr", "egfr_ml_min", "eGFR (mL/min)"),
    (r"fev1", "fev1_pct_predicted", "FEV1 (% predicted)"),
    (r"eosinophil", "eosinophils_cells_ul", "Blood eosinophils (cells/uL)"),
    (r"potassium", "potassium_meq_l", "Serum potassium (mEq/L)"),
    (r"systolic\s+(?:blood\s+pressure|bp)", "systolic_bp_mmhg", "Systolic BP (mmHg)"),
    (r"diastolic\s+(?:blood\s+pressure|bp)", "diastolic_bp_mmhg", "Diastolic BP (mmHg)"),
    (r"\banc\b|absolute\s+neutrophil", "anc_cells_ul", "ANC (cells/uL)"),
    (r"ecog", "ecog_score", "ECOG performance status"),
    (r"her2", "her2_status", "HER2 status"),
    (r"\ber\s*/\s*pr\b|estrogen\s+receptor|progesterone\s+receptor", "er_pr_status", "ER/PR status"),
    (r"\bbmi\b|body\s+mass\s+index", "bmi", "BMI"),
]


class AgentState(TypedDict, total=False):
    patient: Patient
    trial: Trial
    matched_trials: list[dict[str, Any]]
    criteria_chunks: list[dict[str, Any]]
    criteria_evaluation: list[dict[str, Any]]
    fit_score: float | None
    recommendation: str
    summary_rationale: str
    draft_referral_id: int | None
    citations: list[dict[str, Any]]
    tool_trace: list[dict[str, Any]]
    steps_taken: int
    max_steps: int
    deadline_ts: float
    status: str
    error_message: str | None


def _log_tool_call(
    state: AgentState,
    tool_name: str,
    inputs: dict[str, Any],
    output_summary: str,
    started_at: float,
    error: str | None = None,
) -> None:
    trace = state.setdefault("tool_trace", [])
    step_num = len(trace) + 1
    trace.append(
        {
            "step": step_num,
            "tool_name": tool_name,
            "inputs": inputs,
            "output_summary": output_summary,
            "duration_ms": round((time.perf_counter() - started_at) * 1000, 2),
            "error": error,
        }
    )
    state["steps_taken"] = state.get("steps_taken", 0) + 1


def _check_limits(state: AgentState) -> None:
    if state.get("steps_taken", 0) >= state.get("max_steps", 8):
        raise RuntimeError(f"Agent exceeded maximum step limit ({state.get('max_steps', 8)}).")
    if time.monotonic() > state.get("deadline_ts", float("inf")):
        raise TimeoutError("Pre-Screening Agent exceeded configured timeout.")


def _parse_numeric_bound(text: str, lab_regex: str) -> tuple[float | None, float | None]:
    """Extract simple numeric range/threshold bounds from a criterion bullet."""
    low = text.lower()
    lab_group = rf"(?:{lab_regex})"
    num_pat = r"(\d+(?:,\d{3})*(?:\.\d+)?)"
    # Pattern: "between X and Y"
    between = re.search(
        rf"{lab_group}[^.\n]{{0,35}}?between\s+{num_pat}\s*%?\s*(?:and|to|-)\s*{num_pat}",
        low,
    )
    if between:
        return float(between.group(1).replace(",", "")), float(between.group(2).replace(",", ""))

    # Pattern: ">= X" or "at least X" (allow Markdown-escaped "\>=")
    gte = re.search(rf"{lab_group}[^.\n]{{0,30}}?(?:\\?>=|≥|at\s+least)\s*{num_pat}", low)
    if gte:
        return float(gte.group(1).replace(",", "")), None

    # Pattern: "<= X" or "< X" (allow Markdown-escaped "\<=", "=\<", "\<")
    lte = re.search(rf"{lab_group}[^.\n]{{0,30}}?(?:\\?<=|=\\?<|≤|\\?<|less\s+than)\s*{num_pat}", low)
    if lte:
        return None, float(lte.group(1).replace(",", ""))

    return None, None


def compare_profile_to_criterion(
    patient: Patient,
    criterion: dict[str, Any],
    trial: Trial,
    llm_fn=generate_text,
) -> dict[str, Any]:
    """Tool 3: Hybrid deterministic rule + LLM evaluator for one eligibility criterion bullet."""
    c_idx = int(criterion["criterion_index"])
    c_type = str(criterion.get("criterion_type", "general")).lower()
    c_text = str(criterion["criterion_text"]).strip()
    low = c_text.lower()
    citation = f"{trial.nct_id} | {c_type} #{c_idx}"
    labs = patient.lab_flags or {}
    diagnoses_low = [str(d).lower() for d in (patient.diagnoses or [])]
    meds_low = [str(m).lower() for m in (patient.current_medications or [])]

    def build(
        status: str,
        method: str,
        rationale: str,
        missing_lab: str | None = None,
        missing_lab_key: str | None = None,
    ) -> dict[str, Any]:
        return {
            "criterion_index": c_idx,
            "criterion_type": c_type,
            "criterion_text": c_text,
            "status": status,
            "evaluation_method": method,
            "rationale": rationale,
            "missing_lab": missing_lab,
            "missing_lab_key": missing_lab_key,
            "citation": citation,
        }

    # Rule A: Age range check
    age_between = re.search(r"age[d]?\s+(\d+)\s*(?:to|-|and)\s*(\d+)\s*years?", low)
    if age_between:
        lo, hi = int(age_between.group(1)), int(age_between.group(2))
        ok = lo <= patient.age <= hi
        if c_type == "exclusion":
            ok = not ok
        return build(
            "met" if ok else "not_met",
            "rule",
            f"Patient age is {patient.age} yrs; criterion specifies {lo}-{hi} yrs.",
        )

    age_min = re.search(r"aged?\s+(\d+)\s*years?\s+or\s+older", low)
    if age_min:
        lo = int(age_min.group(1))
        ok = patient.age >= lo
        return build(
            "met" if ok else "not_met", "rule", f"Patient age is {patient.age} yrs (minimum {lo})."
        )

    # Rule B: Sex restriction
    if re.search(r"\bfemale\s+patients?\b|\bwomen\b", low) and c_type == "inclusion":
        ok = patient.sex == "FEMALE"
        return build(
            "met" if ok else "not_met",
            "rule",
            f"Patient sex is {patient.sex}; criterion requires FEMALE.",
        )
    if (
        re.search(r"\bmale\s+patients?\b|\bmen\b", low)
        and c_type == "inclusion"
        and "women" not in low
    ):
        ok = patient.sex == "MALE"
        return build(
            "met" if ok else "not_met",
            "rule",
            f"Patient sex is {patient.sex}; criterion requires MALE.",
        )

    # Rule C: Smoking exclusion
    if "smoker" in low or "tobacco" in low:
        smoker = labs.get("smoker_status")
        if smoker is None:
            return build(
                "unknown",
                "rule",
                "Missing required lab flag 'Smoker status' in patient profile.",
                missing_lab="Smoker status",
                missing_lab_key="smoker_status",
            )
        is_current = str(smoker).lower() == "current"
        if c_type == "exclusion":
            return build(
                "not_met" if is_current else "met",
                "rule",
                f"Patient smoker_status is '{smoker}'.",
            )

    # Rule D: Prior biologic / chemotherapy flags
    if "prior biologic" in low:
        val = labs.get("prior_biologic")
        if val is None:
            return build(
                "unknown",
                "rule",
                "Missing required history flag 'Prior biologic' in patient profile.",
                missing_lab="Prior biologic",
                missing_lab_key="prior_biologic",
            )
        if c_type == "exclusion":
            return build(
                "not_met" if val else "met",
                "rule",
                f"prior_biologic={val} against biologic exclusion.",
            )
    if "prior chemotherapy" in low:
        val = labs.get("prior_chemotherapy")
        if val is None:
            return build(
                "unknown",
                "rule",
                "Missing required history flag 'Prior chemotherapy' in patient profile.",
                missing_lab="Prior chemotherapy",
                missing_lab_key="prior_chemotherapy",
            )
        if c_type == "exclusion":
            return build(
                "not_met" if val else "met",
                "rule",
                f"prior_chemotherapy={val} against chemotherapy exclusion.",
            )

    # Rule E: Diagnosis match
    if "diagnosis of" in low or ("confirmed" in low and trial.primary_condition.lower() in low):
        target = trial.primary_condition.lower()
        has_dx = any(target in d or d in target for d in diagnoses_low)
        if has_dx:
            return build(
                "met",
                "rule",
                f"Patient diagnoses {patient.diagnoses} match '{trial.primary_condition}'.",
            )
        return build(
            "unknown",
            "rule",
            f"Verify documented '{trial.primary_condition}' diagnosis (profile has {patient.diagnoses}).",
        )

    # Rule F: Medication check (e.g., Metformin)
    if "metformin" in low and c_type == "inclusion":
        on_med = any("metformin" in m for m in meds_low)
        return build(
            "met" if on_med else "not_met",
            "rule",
            f"Metformin {'found' if on_med else 'not found'} in current_medications {patient.current_medications}.",
        )

    # Rule G: Structured lab value checks + missing-lab highlight (FR-G02)
    for regex, key, label in _LAB_RULES:
        if re.search(regex, low):
            val = labs.get(key)
            if val is None:
                return build(
                    "unknown",
                    "rule",
                    f"Missing required lab value '{label}' in patient profile.",
                    missing_lab=label,
                    missing_lab_key=key,
                )
            # Categorical HER2 check
            if key == "her2_status":
                wants_neg = "negative" in low
                wants_pos = "positive" in low
                v_low = str(val).lower()
                if wants_neg:
                    return build(
                        "met" if v_low == "negative" else "not_met",
                        "rule",
                        f"HER2 status is '{val}' (criterion asks HER2-negative).",
                    )
                if wants_pos:
                    return build(
                        "met" if v_low == "positive" else "not_met",
                        "rule",
                        f"HER2 status is '{val}' (criterion asks HER2-positive).",
                    )
            # Categorical ER/PR check
            if key == "er_pr_status":
                v_norm = str(val).strip().upper()
                if "er-/pr-" in low or "triple-negative" in low or "triple negative" in low:
                    ok = v_norm == "ER-/PR-"
                    if c_type == "exclusion":
                        ok = not ok
                    return build(
                        "met" if ok else "not_met",
                        "rule",
                        f"ER/PR status is '{val}' (criterion references ER-/PR-).",
                    )
                if "er+" in low or "er-positive" in low or "estrogen receptor positive" in low:
                    ok = v_norm.startswith("ER+")
                    if c_type == "exclusion":
                        ok = not ok
                    return build(
                        "met" if ok else "not_met",
                        "rule",
                        f"ER/PR status is '{val}' (criterion references ER-positive).",
                    )
                if "er-" in low or "er-negative" in low or "estrogen receptor negative" in low:
                    ok = v_norm.startswith("ER-")
                    if c_type == "exclusion":
                        ok = not ok
                    return build(
                        "met" if ok else "not_met",
                        "rule",
                        f"ER/PR status is '{val}' (criterion references ER-negative).",
                    )
            # ECOG check (e.g. "0 or 1")
            if key == "ecog_score":
                allowed = [int(d) for d in re.findall(r"\b([0-4])\b", low)]
                if allowed:
                    ok = int(val) in allowed
                    return build(
                        "met" if ok else "not_met",
                        "rule",
                        f"Patient ECOG is {val}; allowed={allowed}.",
                    )

            # Numeric lab bounds
            lo, hi = _parse_numeric_bound(c_text, regex)
            if isinstance(val, (int, float)) and (lo is not None or hi is not None):
                in_range = (lo is None or val >= lo) and (hi is None or val <= hi)
                if c_type == "exclusion":
                    # Exclusion triggers when the patient satisfies the excluded lab condition
                    ok = not in_range
                else:
                    ok = in_range
                return build(
                    "met" if ok else "not_met",
                    "rule",
                    f"Patient {label}={val} evaluated against criterion bounds (min={lo}, max={hi}).",
                )
            return build(
                "unknown",
                "rule",
                f"Lab {label}={val} present; manual clinician verification recommended.",
            )

    # Free-text criterion -> ask configured LLM strictly grounded in criterion + patient profile
    patient_summary = {
        "age": patient.age,
        "sex": patient.sex,
        "diagnoses": patient.diagnoses,
        "current_medications": patient.current_medications,
        "lab_flags": patient.lab_flags,
    }
    sys_prompt = (
        "You evaluate ONE clinical trial eligibility criterion against a synthetic patient profile. "
        'Return ONLY valid JSON: {"status": "met"|"not_met"|"unknown", "rationale": "short sentence"}. '
        'If information is missing from the patient profile, ALWAYS choose "unknown".'
    )
    usr_prompt = (
        f"Criterion ({c_type}): {c_text}\nSynthetic Patient Profile: {json.dumps(patient_summary)}"
    )
    try:
        raw, _ = llm_fn(system_prompt=sys_prompt, user_prompt=usr_prompt)
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        parsed = json.loads(match.group(0)) if match else {}
        st = parsed.get("status", "unknown")
        if st not in {"met", "not_met", "unknown"}:
            st = "unknown"
        rationale = str(parsed.get("rationale", "Evaluated by LLM.")).strip()
        return build(st, "llm", rationale)
    except (LLMClientError, json.JSONDecodeError, ValueError) as exc:
        logger.debug("LLM fallback to unknown for criterion #%d: %s", c_idx, exc)
        return build(
            "unknown",
            "rule+llm",
            "Insufficient structured data or local LLM offline; requires coordinator review.",
        )


def _node_search_trials(state: AgentState, db: Session) -> AgentState:
    """Tool 1: SQL query over Gold trial records."""
    _check_limits(state)
    t0 = time.perf_counter()
    patient = state["patient"]
    trial = state["trial"]
    inputs = {
        "condition": trial.primary_condition,
        "phase": trial.primary_phase,
        "patient_id": patient.id,
    }
    hits, total = sql_search_trials(
        db,
        condition=trial.primary_condition,
        phase=trial.primary_phase,
        patient=patient,
        page=1,
        page_size=5,
    )
    target_hit = next((h for h in hits if h["nct_id"] == trial.nct_id), None)
    state["matched_trials"] = hits
    state["fit_score"] = target_hit["fit_score"] if target_hit else None
    _log_tool_call(
        state,
        "search_trials",
        inputs,
        f"Found {total} matching recruiting trial-site rows; target fit_score={state['fit_score']}.",
        t0,
    )
    return state


def _node_retrieve_criteria(state: AgentState, db: Session) -> AgentState:
    """Tool 2: Vector/corpus retrieval of eligibility criterion chunks for the target trial."""
    _check_limits(state)
    t0 = time.perf_counter()
    trial = state["trial"]
    inputs = {"nct_id": trial.nct_id}

    # Prefer indexed RAG chunks (pgvector table); fall back to Silver eligibility_criteria rows
    chunks = (
        db.execute(
            select(CriteriaChunk)
            .where(
                CriteriaChunk.nct_id == trial.nct_id,
                CriteriaChunk.section.in_(["inclusion", "exclusion", "eligibility"]),
            )
            .order_by(CriteriaChunk.chunk_index.asc())
        )
        .scalars()
        .all()
    )

    if chunks:
        items = [
            {
                "criterion_index": ch.chunk_index,
                "criterion_type": ch.criterion_type or ch.section,
                "criterion_text": re.sub(r"^\[[^\]]+\]\s*", "", ch.chunk_text),
            }
            for ch in chunks
        ]
        source = "criteria_chunks (vector store)"
    else:
        rows = (
            db.execute(
                select(EligibilityCriterion)
                .where(EligibilityCriterion.nct_id == trial.nct_id)
                .order_by(EligibilityCriterion.criterion_index.asc())
            )
            .scalars()
            .all()
        )
        items = [
            {
                "criterion_index": r.criterion_index,
                "criterion_type": r.criterion_type,
                "criterion_text": r.criterion_text,
            }
            for r in rows
        ]
        source = "eligibility_criteria (SQL fallback)"

    state["criteria_chunks"] = items
    _log_tool_call(
        state,
        "retrieve_criteria",
        inputs,
        f"Retrieved {len(items)} criterion bullets from {source}.",
        t0,
    )
    return state


def _node_compare_profile(state: AgentState, llm_fn=generate_text) -> AgentState:
    """Tool 3: Evaluate every retrieved criterion bullet against the synthetic patient profile."""
    _check_limits(state)
    t0 = time.perf_counter()
    patient = state["patient"]
    trial = state["trial"]
    evaluations: list[dict[str, Any]] = []
    citations: list[dict[str, Any]] = []

    for crit in state.get("criteria_chunks", []):
        res = compare_profile_to_criterion(patient, crit, trial, llm_fn=llm_fn)
        evaluations.append(res)
        citations.append(
            {
                "nct_id": trial.nct_id,
                "citation": res["citation"],
                "snippet": res["criterion_text"][:200],
            }
        )

    # Determine overall recommendation conservatively (safe clinical pre-screening logic)
    met_n = sum(1 for e in evaluations if e["status"] == "met")
    not_met_n = sum(1 for e in evaluations if e["status"] == "not_met")
    unknown_n = sum(1 for e in evaluations if e["status"] == "unknown")
    missing_labs = list(dict.fromkeys(e["missing_lab"] for e in evaluations if e.get("missing_lab")))

    if not_met_n > 0:
        recommendation = "DO_NOT_REFER"
    elif unknown_n > 0 or not evaluations:
        recommendation = "REVIEW"
    else:
        recommendation = "REFER"

    state["criteria_evaluation"] = evaluations
    state["citations"] = citations
    state["recommendation"] = recommendation
    state["summary_rationale"] = (
        f"Evaluated {len(evaluations)} criteria for {trial.nct_id}: "
        f"{met_n} met, {not_met_n} not met, {unknown_n} unknown."
        + (f" Missing labs: {', '.join(missing_labs)}." if missing_labs else "")
    )
    _log_tool_call(
        state,
        "compare_profile",
        {"patient_id": patient.id, "nct_id": trial.nct_id, "criteria_count": len(evaluations)},
        state["summary_rationale"],
        t0,
    )
    return state


def _node_draft_referral(state: AgentState, db: Session) -> AgentState:
    """Tool 4: Create a PENDING_APPROVAL referral draft (NEVER 'REFERRED' — FR-M07 / AC-06)."""
    _check_limits(state)
    t0 = time.perf_counter()
    patient = state["patient"]
    trial = state["trial"]

    if state.get("recommendation") == "DO_NOT_REFER":
        state["draft_referral_id"] = None
        _log_tool_call(
            state,
            "draft_referral",
            {"patient_id": patient.id, "nct_id": trial.nct_id},
            "Skipped drafting referral because one or more criteria were NOT_MET.",
            t0,
        )
        return state

    referral = Referral(
        patient_id=patient.id,
        nct_id=trial.nct_id,
        status="PENDING_APPROVAL",  # Hardcoded: agent cannot bypass human approval!
        rationale=state.get("summary_rationale", ""),
    )
    db.add(referral)
    db.flush()
    state["draft_referral_id"] = referral.id
    _log_tool_call(
        state,
        "draft_referral",
        {"patient_id": patient.id, "nct_id": trial.nct_id, "status": "PENDING_APPROVAL"},
        f"Created draft referral #{referral.id} with status=PENDING_APPROVAL (awaiting approver).",
        t0,
    )
    return state


def run_agent(
    *,
    db: Session,
    patient: Patient,
    trial: Trial,
    max_steps: int | None = None,
    timeout_seconds: int | None = None,
    llm_fn=generate_text,
) -> dict[str, Any]:
    """Execute the Pre-Screening Agent workflow via LangGraph (with direct sequential fallback)."""
    limit_steps = max_steps if max_steps is not None else int(os.getenv("AGENT_MAX_STEPS", "8"))
    timeout_sec = (
        timeout_seconds
        if timeout_seconds is not None
        else int(os.getenv("AGENT_TIMEOUT_SECONDS", "90"))
    )

    initial_state: AgentState = {
        "patient": patient,
        "trial": trial,
        "tool_trace": [],
        "steps_taken": 0,
        "max_steps": limit_steps,
        "deadline_ts": time.monotonic() + timeout_sec,
        "status": "COMPLETED",
        "error_message": None,
    }

    try:
        from langgraph.graph import END, START, StateGraph

        graph = StateGraph(AgentState)
        graph.add_node("search_trials", lambda s: _node_search_trials(s, db))
        graph.add_node("retrieve_criteria", lambda s: _node_retrieve_criteria(s, db))
        graph.add_node("compare_profile", lambda s: _node_compare_profile(s, llm_fn=llm_fn))
        graph.add_node("draft_referral", lambda s: _node_draft_referral(s, db))

        graph.add_edge(START, "search_trials")
        graph.add_edge("search_trials", "retrieve_criteria")
        graph.add_edge("retrieve_criteria", "compare_profile")
        graph.add_edge("compare_profile", "draft_referral")
        graph.add_edge("draft_referral", END)

        compiled = graph.compile()
        final_state = compiled.invoke(initial_state)
    except ModuleNotFoundError:
        # Lightweight fallback when langgraph is not installed in a minimal unit test environment
        s = _node_search_trials(initial_state, db)
        s = _node_retrieve_criteria(s, db)
        s = _node_compare_profile(s, llm_fn=llm_fn)
        final_state = _node_draft_referral(s, db)

    return {
        "recommendation": final_state.get("recommendation", "REVIEW"),
        "fit_score": final_state.get("fit_score"),
        "summary_rationale": final_state.get("summary_rationale", ""),
        "criteria_evaluation": final_state.get("criteria_evaluation", []),
        "tool_trace": final_state.get("tool_trace", []),
        "citations": final_state.get("citations", []),
        "draft_referral_id": final_state.get("draft_referral_id"),
        "status": final_state.get("status", "COMPLETED"),
        "error_message": final_state.get("error_message"),
    }
