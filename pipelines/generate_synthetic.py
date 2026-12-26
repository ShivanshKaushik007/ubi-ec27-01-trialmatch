"""Seeded Synthetic Patient Profile Generator (FR-M03, Section 9).

Generates 200 fully de-identified, rule-based synthetic patient profiles using Faker.
NO real patient data is ever used or stored.

Usage:
    python pipelines/generate_synthetic.py --count 200 --seed 42 --output pipelines/data_sample/synthetic_patients.json
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any

from faker import Faker

# Rule-based clinical profiles matching our 4 ingested ClinicalTrials.gov conditions
CONDITION_PROFILES: dict[str, dict[str, Any]] = {
    "Asthma": {
        "medications": ["Albuterol inhaler", "Fluticasone", "Budesonide-formoterol", "Montelukast"],
        "lab_generator": lambda rng: {
            "fev1_pct_predicted": rng.randint(45, 92),
            "eosinophils_cells_ul": rng.choice([120, 210, 340, 480, None]),
            "prior_biologic": rng.random() < 0.25,
            "smoker_status": rng.choice(["never", "former", "current"]),
        },
        "sex_weights": {"FEMALE": 0.55, "MALE": 0.45},
        "age_range": (18, 78),
    },
    "Type 2 Diabetes": {
        "medications": [
            "Metformin",
            "Empagliflozin",
            "Sitagliptin",
            "Insulin glargine",
            "Lisinopril",
        ],
        "lab_generator": lambda rng: {
            "hba1c_pct": round(rng.uniform(6.4, 10.8), 1),
            "egfr_ml_min": rng.choice([38, 52, 68, 84, 95, None]),
            "bmi": round(rng.uniform(24.0, 41.0), 1),
            "fasting_glucose_mg_dl": rng.randint(118, 260),
        },
        "sex_weights": {"FEMALE": 0.48, "MALE": 0.52},
        "age_range": (25, 80),
    },
    "Breast Cancer": {
        "medications": ["Letrozole", "Tamoxifen", "Palbociclib", "Capecitabine", "Ondansetron"],
        "lab_generator": lambda rng: {
            "ecog_score": rng.choice([0, 1, 2]),
            "her2_status": rng.choice(["positive", "negative", "low", None]),
            "er_pr_status": rng.choice(["ER+/PR+", "ER+/PR-", "ER-/PR-"]),
            "prior_chemotherapy": rng.random() < 0.55,
            "anc_cells_ul": rng.choice([1200, 1800, 2400, 3500, None]),
        },
        "sex_weights": {"FEMALE": 0.97, "MALE": 0.03},
        "age_range": (28, 79),
    },
    "Hypertension": {
        "medications": ["Amlodipine", "Losartan", "Hydrochlorothiazide", "Metoprolol", "Ramipril"],
        "lab_generator": lambda rng: {
            "systolic_bp_mmhg": rng.randint(128, 182),
            "diastolic_bp_mmhg": rng.randint(78, 112),
            "egfr_ml_min": rng.choice([45, 62, 79, 92, None]),
            "potassium_meq_l": rng.choice([3.6, 4.1, 4.7, 5.2, None]),
        },
        "sex_weights": {"FEMALE": 0.49, "MALE": 0.51},
        "age_range": (22, 82),
    },
}

LOCATIONS: list[dict[str, Any]] = [
    {"city": "Boston", "country": "United States", "latitude": 42.3601, "longitude": -71.0589},
    {"city": "New York", "country": "United States", "latitude": 40.7128, "longitude": -74.0060},
    {"city": "Chicago", "country": "United States", "latitude": 41.8781, "longitude": -87.6298},
    {"city": "Houston", "country": "United States", "latitude": 29.7604, "longitude": -95.3698},
    {"city": "London", "country": "United Kingdom", "latitude": 51.5072, "longitude": -0.1276},
    {"city": "Toronto", "country": "Canada", "latitude": 43.6532, "longitude": -79.3832},
    {"city": "Berlin", "country": "Germany", "latitude": 52.5200, "longitude": 13.4050},
    {"city": "Mumbai", "country": "India", "latitude": 19.0760, "longitude": 72.8777},
    {"city": "Bengaluru", "country": "India", "latitude": 12.9716, "longitude": 77.5946},
    {"city": "Lucknow", "country": "India", "latitude": 26.8467, "longitude": 80.9462},
    {"city": "Sydney", "country": "Australia", "latitude": -33.8688, "longitude": 151.2093},
    {"city": "Paris", "country": "France", "latitude": 48.8566, "longitude": 2.3522},
]


def _pick_sex(rng: random.Random, weights: dict[str, float]) -> str:
    return "FEMALE" if rng.random() < weights.get("FEMALE", 0.5) else "MALE"


def generate_patients(count: int = 200, seed: int = 42) -> list[dict[str, Any]]:
    """Generate `count` reproducible synthetic patient profiles using a fixed seed."""
    rng = random.Random(seed)
    fake = Faker()
    Faker.seed(seed)

    condition_names = list(CONDITION_PROFILES.keys())
    patients: list[dict[str, Any]] = []

    for i in range(1, count + 1):
        primary_cond = condition_names[(i - 1) % len(condition_names)]
        profile = CONDITION_PROFILES[primary_cond]
        min_a, max_a = profile["age_range"]
        age = rng.randint(min_a, max_a)
        sex = _pick_sex(rng, profile["sex_weights"])

        # Occasionally add a realistic comorbidity (e.g. Diabetes + Hypertension)
        diagnoses = [primary_cond]
        if rng.random() < 0.30:
            if primary_cond == "Type 2 Diabetes":
                diagnoses.append("Hypertension")
            elif primary_cond == "Hypertension":
                diagnoses.append("Type 2 Diabetes")
            else:
                secondary = rng.choice([c for c in condition_names if c != primary_cond])
                diagnoses.append(secondary)

        med_pool = list(profile["medications"])
        med_count = rng.randint(1, min(3, len(med_pool)))
        medications = sorted(rng.sample(med_pool, k=med_count))

        lab_flags = profile["lab_generator"](rng)
        # Drop None values so some profiles intentionally lack a lab (supports FR-G02 / unknown status!)
        lab_flags = {k: v for k, v in lab_flags.items() if v is not None}

        loc = rng.choice(LOCATIONS)
        # Use clearly synthetic display code; no real names/SSNs/MRNs
        patients.append(
            {
                "external_code": f"SYN-PT-{i:04d}",
                "display_name": f"Synthetic Patient {i:04d} ({fake.first_name()})",
                "age": age,
                "sex": sex,
                "diagnoses": diagnoses,
                "current_medications": medications,
                "city": loc["city"],
                "country": loc["country"],
                "latitude": loc["latitude"],
                "longitude": loc["longitude"],
                "lab_flags": lab_flags,
                "is_synthetic": True,
            }
        )

    return patients


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate seeded synthetic patient profiles.")
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("pipelines/data_sample/synthetic_patients.json"),
    )
    args = parser.parse_args()

    patients = generate_patients(count=args.count, seed=args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(patients, indent=2), encoding="utf-8")
    print(f"Generated {len(patients)} synthetic patients (seed={args.seed}) -> {args.output}")


if __name__ == "__main__":
    main()
