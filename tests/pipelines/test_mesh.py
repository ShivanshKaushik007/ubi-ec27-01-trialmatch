"""Unit tests for offline MeSH mapping, Silver/Gold enrichment, DQ check #8, and backfill."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import create_engine, text

from pipelines.backfill_mesh import backfill_mesh_columns
from pipelines.build_gold import build_gold_tables
from pipelines.mesh import (
    expand_mesh_query,
    extract_mesh_from_study,
    map_study_conditions_to_mesh,
    map_text_to_mesh,
    search_mesh_catalog,
)
from pipelines.quality_checks import run_quality_checks
from pipelines.transform_silver import build_silver_tables

SAMPLE_FILE = Path("pipelines/data_sample/sample_studies.json")


def test_extract_mesh_from_study_parses_ctgov_and_filters_invalid() -> None:
    study = {
        "derivedSection": {
            "conditionBrowseModule": {
                "meshes": [
                    {"id": "D001249", "term": "Asthma"},
                    {"id": "INVALID", "term": "Bad Entry"},
                    {"id": "d001249", "term": "Asthma Duplicate"},
                ],
                "ancestors": [
                    {"id": "D012140", "term": "Respiratory Tract Diseases"},
                    {"id": "D001982", "term": "Bronchial Diseases"},
                ],
            }
        }
    }
    terms, ancestors = extract_mesh_from_study(study)
    assert terms == [{"id": "D001249", "term": "Asthma", "source": "ctgov"}]
    assert len(ancestors) == 2
    assert {a["id"] for a in ancestors} == {"D012140", "D001982"}


def test_map_text_to_mesh_synonyms_ids_and_boundaries() -> None:
    t2dm_terms, t2dm_anc = map_text_to_mesh("T2DM")
    assert t2dm_terms == [{"id": "D003924", "term": "Diabetes Mellitus, Type 2", "source": "taxonomy"}]
    assert any(a["id"] == "D044882" for a in t2dm_anc)

    bp_terms, _ = map_text_to_mesh("High Blood Pressure")
    assert bp_terms[0]["id"] == "D006973"

    tnbc_terms, _ = map_text_to_mesh("TNBC")
    assert any(t["id"] == "D064726" for t in tnbc_terms)

    id_terms, id_anc = map_text_to_mesh("d001943")
    assert id_terms[0]["id"] == "D001943"
    assert any(a["id"] == "D009369" for a in id_anc)

    # Word boundary guard: abbreviations must not match inside unrelated words
    assert map_text_to_mesh("abhtnc xt2dx") == ([], [])
    assert map_text_to_mesh("Rare Unknown Condition XYZ") == ([], [])


def test_map_study_conditions_prefers_ctgov_over_taxonomy() -> None:
    study = {
        "derivedSection": {
            "conditionBrowseModule": {
                "meshes": [{"id": "D001249", "term": "Asthma"}],
                "ancestors": [{"id": "D012140", "term": "Respiratory Tract Diseases"}],
            }
        }
    }
    mapped = map_study_conditions_to_mesh(study, ["Asthma"], "Asthma")
    asthma = next(t for t in mapped["mesh_terms"] if t["id"] == "D001249")
    assert asthma["source"] == "ctgov"
    assert "D001249" in mapped["mesh_ids"]
    assert "D012140" in mapped["mesh_ids"]
    # Descriptor ID must never appear inside its own ancestors list
    assert all(a["id"] != "D001249" for a in mapped["mesh_ancestors"])


def test_expand_mesh_query_specificity_and_hierarchy() -> None:
    t2dm = expand_mesh_query("T2DM")
    assert t2dm["descriptor_ids"] == ["D003924"]
    assert t2dm["hierarchy_ids"] == []
    assert any(m["id"] == "D003920" and m["relation"] == "ancestor" for m in t2dm["matched_terms"])

    # Full phrase must NOT widen to Diabetes Mellitus category + T1DM
    full_t2 = expand_mesh_query("Diabetes Mellitus, Type 2")
    assert full_t2["descriptor_ids"] == ["D003924"]
    assert "D003922" not in full_t2["all_mesh_ids"]

    # Broader category expands to child descriptors via hierarchy_ids
    resp = expand_mesh_query("Respiratory Tract Diseases")
    assert resp["descriptor_ids"] == []
    assert "D012140" in resp["hierarchy_ids"]
    assert "D001249" in resp["hierarchy_ids"]  # Asthma
    assert "D029424" in resp["hierarchy_ids"]  # COPD

    dm = expand_mesh_query("Diabetes Mellitus")
    assert "D003920" in dm["hierarchy_ids"]
    assert "D003924" in dm["hierarchy_ids"]
    assert "D003922" in dm["hierarchy_ids"]

    breast = expand_mesh_query("D001943")
    assert breast["descriptor_ids"] == ["D001943"]
    assert "D064726" in breast["hierarchy_ids"]

    assert expand_mesh_query("   ")["all_mesh_ids"] == []


def test_search_mesh_catalog() -> None:
    hits = search_mesh_catalog("high blood pressure")
    assert any(h["id"] == "D006973" for h in hits)
    id_hits = search_mesh_catalog("D012140")
    assert id_hits[0]["term"] == "Respiratory Tract Diseases"
    assert id_hits[0]["kind"] == "category"


def test_silver_gold_mesh_enrichment_and_dq_check() -> None:
    silver = build_silver_tables(SAMPLE_FILE, ingestion_date="2026-12-29")
    studies = silver["studies"]

    # NCT90000001 carries derivedSection -> ctgov source
    s1 = studies.loc[studies["nct_id"] == "NCT90000001"].iloc[0]
    assert any(t["id"] == "D001249" and t["source"] == "ctgov" for t in s1["mesh_terms"])
    assert "D012140" in s1["mesh_ids"]

    # NCT90000003 has no derivedSection -> taxonomy fallback
    s3 = studies.loc[studies["nct_id"] == "NCT90000003"].iloc[0]
    assert any(t["id"] == "D001943" and t["source"] == "taxonomy" for t in s3["mesh_terms"])

    gold = build_gold_tables(silver)
    assert "mesh_terms" in gold["trial_search_view"].columns
    assert "mesh_ids" in gold["trial_search_view"].columns

    # DQ check catches invalid MeSH IDs
    bad = studies.copy()
    bad.at[0, "mesh_ids"] = ["NOT_A_MESH_ID"]
    bad_checks = {c["check_name"]: c for c in run_quality_checks({**silver, "studies": bad})}
    assert bad_checks["mesh_terms_mapped"]["passed"] is False
    assert bad_checks["mesh_terms_mapped"]["severity"] == "warning"


def test_backfill_mesh_columns_is_idempotent() -> None:
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE trials (
                    nct_id TEXT PRIMARY KEY,
                    conditions TEXT,
                    primary_condition TEXT,
                    mesh_terms TEXT DEFAULT '[]',
                    mesh_ancestors TEXT DEFAULT '[]',
                    mesh_ids TEXT DEFAULT '[]'
                )
                """
            )
        )
        conn.execute(
            text(
                "INSERT INTO trials (nct_id, conditions, primary_condition) VALUES "
                "('NCT90000001', 'Type 2 Diabetes | Obesity', 'Type 2 Diabetes'), "
                "('NCT90000002', 'Unmapped Syndrome', 'Unmapped Syndrome')"
            )
        )

    first = backfill_mesh_columns(engine, only_empty=True)
    assert first == {"checked": 2, "updated": 1, "unmapped": 1}

    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT mesh_ids FROM trials WHERE nct_id = 'NCT90000001'")
        ).fetchone()
    ids = json.loads(row[0])
    assert "D003924" in ids
    assert "D009765" in ids
    assert "D008659" in ids

    second = backfill_mesh_columns(engine, only_empty=True)
    assert second == {"checked": 2, "updated": 0, "unmapped": 1}
