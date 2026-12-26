"""Pure unit tests for trial search distance calculation, protocol gates, and fit scoring."""

from __future__ import annotations

from types import SimpleNamespace

from backend.app.services.trial_search import (
    check_protocol_gates,
    classify_distance_band,
    compute_fit_score,
    haversine_km,
)


def test_haversine_and_distance_bands() -> None:
    # Boston -> New York is ~306 km
    dist = haversine_km(42.3601, -71.0589, 40.7128, -74.0060)
    assert 290 <= dist <= 320
    assert classify_distance_band(dist) == "251-1000 km"
    assert classify_distance_band(10) == "<=50 km"
    assert classify_distance_band(120) == "51-250 km"
    assert classify_distance_band(1500) == ">1000 km"
    assert classify_distance_band(None) == "Unknown"


def test_protocol_gates_separate_from_fit_score() -> None:
    trial = SimpleNamespace(
        primary_condition="Breast Cancer",
        conditions="Breast Cancer",
        primary_phase="PHASE3",
        min_age_years=18.0,
        max_age_years=75.0,
        sex="FEMALE",
    )
    female_patient = SimpleNamespace(
        age=50,
        sex="FEMALE",
        diagnoses=["Breast Cancer"],
        lab_flags={"her2_status": "negative", "ecog_score": 1},
    )
    male_patient = SimpleNamespace(
        age=80,
        sex="MALE",
        diagnoses=["Breast Cancer"],
        lab_flags={"her2_status": "negative", "ecog_score": 1},
    )

    ok_f, notes_f = check_protocol_gates(trial, female_patient)
    ok_m, notes_m = check_protocol_gates(trial, male_patient)
    assert ok_f is True
    assert ok_m is False
    assert any("above maximum" in n for n in notes_m)
    assert any("restricts sex" in n for n in notes_m)

    # Fit score is strictly non-demographic: identical inputs give identical fit score!
    score_f, breakdown_f = compute_fit_score(trial, female_patient, distance_km=25.0)
    score_m, breakdown_m = compute_fit_score(trial, male_patient, distance_km=25.0)
    assert score_f == score_m
    assert breakdown_f == breakdown_m
    assert breakdown_f["condition_match"] == 50.0
    assert breakdown_f["site_proximity"] == 20.0
