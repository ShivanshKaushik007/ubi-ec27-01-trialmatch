"""Unit tests for chunking, RAG grounding/abstention, and Pre-Screening Agent."""

from __future__ import annotations

import math
from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from ai.agent import compare_profile_to_criterion, run_agent
from ai.chunking import build_chunks_for_trial, split_long_text
from ai.rag import ABSTENTION_TEXT, answer_question
from backend.app.core.database import Base
from backend.app.models.entities import (
    CriteriaChunk,
    EligibilityCriterion,
    Patient,
    Referral,
    Trial,
    TrialSite,
)


def _toy_embed(text: str) -> list[float]:
    """Deterministic 4-dim bag-of-concept embedding for offline unit tests."""
    low = text.lower()
    vec = [
        1.0
        if ("asthma" in low or "smoker" in low or "washout" in low or "biologic" in low)
        else 0.0,
        1.0 if ("diabetes" in low or "hba1c" in low or "metformin" in low) else 0.0,
        1.0 if ("breast" in low or "chemotherapy" in low or "her2" in low) else 0.0,
        1.0 if ("hypertension" in low or "potassium" in low or "blood pressure" in low) else 0.0,
    ]
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def test_chunking_by_bullet_and_overlap() -> None:
    chunks = build_chunks_for_trial(
        nct_id="NCT90000001",
        primary_condition="Asthma",
        primary_phase="PHASE3",
        min_age_years=18.0,
        max_age_years=75.0,
        sex="ALL",
        brief_summary="Short asthma trial summary.",
        arms_interventions_text="Arm: Active\nIntervention: Sample-Mab",
        criteria_bullets=[
            {
                "criterion_type": "inclusion",
                "criterion_index": 1,
                "criterion_text": "Age 18 to 75 years.",
            },
            {
                "criterion_type": "exclusion",
                "criterion_index": 2,
                "criterion_text": "Current smoker.",
            },
        ],
    )
    sections = [c["section"] for c in chunks]
    assert sections == [
        "inclusion",
        "exclusion",
        "brief_summary",
        "arms_interventions",
        "arms_interventions",
    ]
    assert "NCT90000001" in chunks[0]["chunk_text"]

    long_text = " ".join(f"word{i}" for i in range(500))
    pieces = split_long_text(long_text, max_words=200, overlap_words=50)
    assert len(pieces) >= 3


def test_rag_cites_and_abstains_on_unanswerable() -> None:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Session = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)

    with Session() as db:
        db.add(
            Trial(
                nct_id="NCT90000001",
                brief_title="Asthma Study",
                overall_status="RECRUITING",
                phases="PHASE3",
                primary_phase="PHASE3",
                conditions="Asthma",
                primary_condition="Asthma",
                ingestion_date="2026-12-26",
            )
        )
        chunk_text = "[NCT90000001 | exclusion criterion #2] Prior biologic requires a 16-week washout period."
        db.add(
            CriteriaChunk(
                nct_id="NCT90000001",
                section="exclusion",
                criterion_type="exclusion",
                chunk_index=2,
                primary_condition="Asthma",
                primary_phase="PHASE3",
                min_age_years=18.0,
                max_age_years=75.0,
                sex="ALL",
                chunk_text=chunk_text,
                content_hash="abc",
                embedding=_toy_embed(chunk_text),
            )
        )
        db.commit()

        # Answerable question -> citation returned
        ok = answer_question(
            db,
            question="What washout period for biologic therapy?",
            embed_fn=_toy_embed,
            llm_fn=lambda system_prompt, user_prompt: (
                "16-week washout [NCT90000001 | exclusion].",
                "mock",
            ),
        )
        assert ok["abstained"] is False
        assert ok["citations"][0]["nct_id"] == "NCT90000001"

        # Unanswerable question -> abstains via similarity threshold (AC-12)
        unans = answer_question(
            db,
            question="What was Pfizer stock price yesterday?",
            embed_fn=_toy_embed,
            llm_fn=lambda system_prompt, user_prompt: ("should not be called", "mock"),
        )
        assert unans["abstained"] is True
        assert unans["answer"] == ABSTENTION_TEXT
        assert unans["citations"] == []


def test_rag_lazy_indexes_unembedded_trial_and_filters_headers() -> None:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Session = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)

    with Session() as db:
        db.add(
            Trial(
                nct_id="NCT90000002",
                brief_title="Diabetes Metformin Trial",
                brief_summary="Evaluates glycemic control in adults with Type 2 Diabetes.",
                overall_status="RECRUITING",
                phases="PHASE3",
                primary_phase="PHASE3",
                conditions="Type 2 Diabetes",
                primary_condition="Type 2 Diabetes",
                minimum_age_raw="18 Years",
                maximum_age_raw="70 Years",
                min_age_years=18.0,
                max_age_years=70.0,
                sex="FEMALE",
                enrollment_count=120,
                ingestion_date="2026-12-26",
            )
        )
        db.add_all(
            [
                EligibilityCriterion(
                    nct_id="NCT90000002",
                    criterion_type="inclusion",
                    criterion_index=1,
                    criterion_text="INCLUSION CRITERIA:",
                ),
                EligibilityCriterion(
                    nct_id="NCT90000002",
                    criterion_type="exclusion",
                    criterion_index=3,
                    criterion_text=".",
                ),
                EligibilityCriterion(
                    nct_id="NCT90000002",
                    criterion_type="inclusion",
                    criterion_index=2,
                    criterion_text="On stable metformin therapy for at least 12 weeks.",
                ),
            ]
        )
        db.commit()

        captured_prompts: list[str] = []

        def fake_llm(system_prompt: str, user_prompt: str) -> tuple[str, str]:
            captured_prompts.append(user_prompt)
            return (
                "Requires females aged 18 to 70 [NCT90000002 | trial_metadata] "
                "on metformin [NCT90000002 | inclusion]. Not found in the available sources.",
                "mock",
            )

        resp = answer_question(
            db,
            question="What age, sex, and metformin criteria apply?",
            nct_id="NCT90000002",
            embed_fn=_toy_embed,
            llm_fn=fake_llm,
        )
        assert resp["abstained"] is False
        assert "not found in the available sources" not in resp["answer"].lower()
        sections = [c["section"] for c in resp["citations"]]
        assert "trial_metadata" in sections
        assert "inclusion" in sections
        assert "exclusion" not in sections
        assert sections[-1] == "trial_metadata"
        assert "Sex eligibility: FEMALE" in captured_prompts[0]
        assert "INCLUSION CRITERIA:" not in captured_prompts[0]

        # Persisted chunks are now stored in criteria_chunks
        persisted = db.query(CriteriaChunk).filter_by(nct_id="NCT90000002").count()
        assert persisted >= 3

        # Empty LLM response safely counts as abstention
        empty_resp = answer_question(
            db,
            question="What age criteria apply?",
            nct_id="NCT90000002",
            embed_fn=_toy_embed,
            llm_fn=lambda system_prompt, user_prompt: ("   ", "mock"),
        )
        assert empty_resp["abstained"] is True
        assert empty_resp["answer"] == ABSTENTION_TEXT
        assert empty_resp["citations"] == []


def test_hybrid_rule_eval_and_missing_lab_flag() -> None:
    trial = SimpleNamespace(nct_id="NCT90000001", primary_condition="Asthma")
    patient = SimpleNamespace(
        age=45,
        sex="FEMALE",
        diagnoses=["Asthma"],
        current_medications=["Albuterol"],
        lab_flags={"smoker_status": "never"},  # eosinophils intentionally omitted (FR-G02)
    )

    age_res = compare_profile_to_criterion(
        patient,
        {
            "criterion_index": 1,
            "criterion_type": "inclusion",
            "criterion_text": "Age 18 to 75 years.",
        },
        trial,
    )
    assert age_res["status"] == "met"
    assert age_res["evaluation_method"] == "rule"

    lab_res = compare_profile_to_criterion(
        patient,
        {
            "criterion_index": 2,
            "criterion_type": "inclusion",
            "criterion_text": "Blood eosinophils >= 300 cells/uL.",
        },
        trial,
    )
    assert lab_res["status"] == "unknown"
    assert lab_res["missing_lab"] == "Blood eosinophils (cells/uL)"
    assert lab_res["missing_lab_key"] == "eosinophils_cells_ul"


def test_missing_lab_key_label_consistency_and_extended_rules() -> None:
    trial = SimpleNamespace(nct_id="NCT90000099", primary_condition="Breast Cancer")
    empty_patient = SimpleNamespace(
        age=52,
        sex="FEMALE",
        diagnoses=["Breast Cancer"],
        current_medications=[],
        lab_flags={},
    )

    expected_missing = [
        ("Current smoker or tobacco use.", "exclusion", "Smoker status", "smoker_status"),
        ("Prior biologic therapy within 16 weeks.", "exclusion", "Prior biologic", "prior_biologic"),
        ("Prior chemotherapy allowed.", "exclusion", "Prior chemotherapy", "prior_chemotherapy"),
        ("Diastolic BP >= 90 mmHg.", "exclusion", "Diastolic BP (mmHg)", "diastolic_bp_mmhg"),
        ("Fasting plasma glucose >= 126 mg/dL.", "inclusion", "Fasting glucose (mg/dL)", "fasting_glucose_mg_dl"),
        ("ER/PR status documented as ER-positive.", "inclusion", "ER/PR status", "er_pr_status"),
    ]
    for idx, (text, ctype, exp_label, exp_key) in enumerate(expected_missing, start=1):
        res = compare_profile_to_criterion(
            empty_patient,
            {"criterion_index": idx, "criterion_type": ctype, "criterion_text": text},
            trial,
        )
        assert res["status"] == "unknown"
        assert res["missing_lab"] == exp_label
        assert res["missing_lab_key"] == exp_key

    # Present values for the 3 newly aligned labs evaluate deterministically
    pt_with_labs = SimpleNamespace(
        age=52,
        sex="FEMALE",
        diagnoses=["Breast Cancer", "Hypertension", "Type 2 Diabetes"],
        current_medications=[],
        lab_flags={
            "diastolic_bp_mmhg": 95,
            "fasting_glucose_mg_dl": 140,
            "er_pr_status": "ER+/PR+",
        },
    )
    dbp_excl = compare_profile_to_criterion(
        pt_with_labs,
        {"criterion_index": 10, "criterion_type": "exclusion", "criterion_text": "Diastolic blood pressure >= 90 mmHg."},
        trial,
    )
    assert dbp_excl["status"] == "not_met"

    fpg_incl = compare_profile_to_criterion(
        pt_with_labs,
        {"criterion_index": 11, "criterion_type": "inclusion", "criterion_text": "Fasting glucose >= 126 mg/dL."},
        trial,
    )
    assert fpg_incl["status"] == "met"

    er_incl = compare_profile_to_criterion(
        pt_with_labs,
        {"criterion_index": 12, "criterion_type": "inclusion", "criterion_text": "Documented ER-positive ER/PR tumor status."},
        trial,
    )
    assert er_incl["status"] == "met"

    er_excl = compare_profile_to_criterion(
        pt_with_labs,
        {"criterion_index": 13, "criterion_type": "exclusion", "criterion_text": "Documented ER-positive ER/PR tumor status."},
        trial,
    )
    assert er_excl["status"] == "not_met"

    tnbc_incl = compare_profile_to_criterion(
        SimpleNamespace(
            age=52,
            sex="FEMALE",
            diagnoses=["Breast Cancer"],
            current_medications=[],
            lab_flags={"er_pr_status": "ER-/PR-"},
        ),
        {"criterion_index": 14, "criterion_type": "inclusion", "criterion_text": "Confirmed triple-negative (ER/PR) breast cancer."},
        trial,
    )
    assert tnbc_incl["status"] == "met"


def test_agent_summary_deduplicates_missing_labs() -> None:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Session = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)

    with Session() as db:
        trial = Trial(
            nct_id="NCT90000003",
            brief_title="Type 2 Diabetes Study",
            overall_status="RECRUITING",
            phases="PHASE3",
            primary_phase="PHASE3",
            conditions="Type 2 Diabetes",
            primary_condition="Type 2 Diabetes",
            min_age_years=18.0,
            max_age_years=75.0,
            sex="ALL",
            ingestion_date="2026-12-29",
        )
        db.add(trial)
        db.add(
            TrialSite(
                nct_id="NCT90000003",
                site_index=1,
                facility="Demo Site",
                city="Lucknow",
                country="India",
                site_status="RECRUITING",
            )
        )
        db.add_all(
            [
                EligibilityCriterion(
                    nct_id="NCT90000003",
                    criterion_type="inclusion",
                    criterion_index=1,
                    criterion_text="HbA1c >= 7.0% at screening.",
                ),
                EligibilityCriterion(
                    nct_id="NCT90000003",
                    criterion_type="exclusion",
                    criterion_index=2,
                    criterion_text="HbA1c >= 11.0% at baseline.",
                ),
                EligibilityCriterion(
                    nct_id="NCT90000003",
                    criterion_type="exclusion",
                    criterion_index=3,
                    criterion_text="Current smoker.",
                ),
            ]
        )
        patient = Patient(
            external_code="SYN-PT-9003",
            display_name="Sparse Lab Patient",
            age=50,
            sex="MALE",
            diagnoses=["Type 2 Diabetes"],
            current_medications=[],
            country="India",
            lab_flags={},
            is_synthetic=True,
        )
        db.add(patient)
        db.commit()

        result = run_agent(db=db, patient=patient, trial=trial)
        assert result["summary_rationale"].endswith("Missing labs: HbA1c (%), Smoker status.")
        assert [c["missing_lab_key"] for c in result["criteria_evaluation"]] == [
            "hba1c_pct",
            "hba1c_pct",
            "smoker_status",
        ]


def test_parse_numeric_bound_alternation_and_markdown_escape() -> None:
    trial = SimpleNamespace(nct_id="NCT05812807", primary_condition="Breast Cancer")
    patient_ok = SimpleNamespace(
        age=43,
        sex="FEMALE",
        diagnoses=["Breast Cancer"],
        current_medications=["Letrozole"],
        lab_flags={"anc_cells_ul": 3500, "bmi": 28.0},
    )
    anc_ok = compare_profile_to_criterion(
        patient_ok,
        {
            "criterion_index": 25,
            "criterion_type": "inclusion",
            "criterion_text": r"Absolute neutrophil count (ANC) \>= 1,000/mm\^3",
        },
        trial,
    )
    assert anc_ok["status"] == "met"
    assert "min=1000.0" in anc_ok["rationale"]

    patient_low_anc = SimpleNamespace(
        age=43,
        sex="FEMALE",
        diagnoses=["Breast Cancer"],
        current_medications=["Letrozole"],
        lab_flags={"anc_cells_ul": 500},
    )
    anc_low = compare_profile_to_criterion(
        patient_low_anc,
        {
            "criterion_index": 25,
            "criterion_type": "inclusion",
            "criterion_text": r"Absolute neutrophil count (ANC) \>= 1,000/mm\^3",
        },
        trial,
    )
    assert anc_low["status"] == "not_met"

    bmi_between = compare_profile_to_criterion(
        patient_ok,
        {
            "criterion_index": 4,
            "criterion_type": "inclusion",
            "criterion_text": "BMI between 20 and 35 kg/m2",
        },
        trial,
    )
    assert bmi_between["status"] == "met"
    assert "min=20.0, max=35.0" in bmi_between["rationale"]

    bmi_gt_escaped = compare_profile_to_criterion(
        patient_ok,
        {
            "criterion_index": 5,
            "criterion_type": "inclusion",
            "criterion_text": r"BMI \>23 Kg/m2",
        },
        trial,
    )
    assert bmi_gt_escaped["status"] == "unknown"


def test_agent_produces_trace_citations_and_pending_referral() -> None:
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Session = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)

    with Session() as db:
        trial = Trial(
            nct_id="NCT90000001",
            brief_title="Phase 3 Asthma Study",
            overall_status="RECRUITING",
            phases="PHASE3",
            primary_phase="PHASE3",
            conditions="Asthma",
            primary_condition="Asthma",
            min_age_years=18.0,
            max_age_years=75.0,
            sex="ALL",
            ingestion_date="2026-12-26",
        )
        db.add(trial)
        db.add(
            TrialSite(
                nct_id="NCT90000001",
                site_index=1,
                facility="Lucknow Site",
                city="Lucknow",
                country="India",
                site_status="RECRUITING",
            )
        )
        db.add_all(
            [
                EligibilityCriterion(
                    nct_id="NCT90000001",
                    criterion_type="inclusion",
                    criterion_index=1,
                    criterion_text="Age 18 to 75 years.",
                ),
                EligibilityCriterion(
                    nct_id="NCT90000001",
                    criterion_type="inclusion",
                    criterion_index=2,
                    criterion_text="Diagnosis of Asthma.",
                ),
            ]
        )
        patient = Patient(
            external_code="SYN-PT-9001",
            display_name="Synthetic Test",
            age=40,
            sex="FEMALE",
            diagnoses=["Asthma"],
            current_medications=["Albuterol"],
            country="India",
            lab_flags={"fev1_pct_predicted": 65},
            is_synthetic=True,
        )
        db.add(patient)
        db.commit()

        result = run_agent(db=db, patient=patient, trial=trial)
        assert result["recommendation"] == "REFER"
        assert len(result["criteria_evaluation"]) == 2
        assert all(c["citation"].startswith("NCT90000001") for c in result["criteria_evaluation"])
        assert [t["tool_name"] for t in result["tool_trace"]] == [
            "search_trials",
            "retrieve_criteria",
            "compare_profile",
            "draft_referral",
        ]

        # Safety guarantee (FR-M07 / AC-06): agent can ONLY draft PENDING_APPROVAL
        draft = db.get(Referral, result["draft_referral_id"])
        assert draft is not None
        assert draft.status == "PENDING_APPROVAL"


def test_ingest_trial_corpus_filters_by_nct_ids() -> None:
    from ai.ingest_corpus import ingest_trial_corpus

    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Session = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)

    with Session() as db:
        db.add_all(
            [
                Trial(
                    nct_id="NCT90000101",
                    brief_title="Asthma Changed Study",
                    overall_status="RECRUITING",
                    phases="PHASE3",
                    primary_phase="PHASE3",
                    conditions="Asthma",
                    primary_condition="Asthma",
                    ingestion_date="2026-12-29",
                ),
                Trial(
                    nct_id="NCT90000102",
                    brief_title="Diabetes Unchanged Study",
                    overall_status="RECRUITING",
                    phases="PHASE3",
                    primary_phase="PHASE3",
                    conditions="Type 2 Diabetes",
                    primary_condition="Type 2 Diabetes",
                    ingestion_date="2026-12-29",
                ),
            ]
        )
        db.add_all(
            [
                EligibilityCriterion(
                    nct_id="NCT90000101",
                    criterion_type="inclusion",
                    criterion_index=1,
                    criterion_text="Diagnosis of Asthma.",
                ),
                EligibilityCriterion(
                    nct_id="NCT90000102",
                    criterion_type="inclusion",
                    criterion_index=1,
                    criterion_text="Diagnosis of Type 2 Diabetes.",
                ),
            ]
        )
        db.commit()

        stats = ingest_trial_corpus(
            db,
            nct_ids=["NCT90000101"],
            embed_fn=lambda texts: [_toy_embed(t) for t in texts],
        )
        assert stats["trials_scanned"] == 1
        assert stats["chunks_upserted"] >= 1
        indexed_ncts = {row[0] for row in db.query(CriteriaChunk.nct_id).all()}
        assert indexed_ncts == {"NCT90000101"}

        # Empty changed_nct_ids list short-circuits safely
        empty_stats = ingest_trial_corpus(db, nct_ids=[], embed_fn=lambda texts: [])
        assert empty_stats == {"trials_scanned": 0, "chunks_upserted": 0, "chunks_skipped": 0}
