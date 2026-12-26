"""Idempotent seed script for demo users and 200 synthetic patients.

Reads demo credentials strictly from environment variables (`.env`) — never hard-coded
real secrets. Safe to re-run multiple times without creating duplicates.

Usage:
    python -m backend.app.seed
"""

from __future__ import annotations

import logging
from pathlib import Path

from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.database import SessionLocal
from backend.app.models.entities import Patient, User

logger = logging.getLogger(__name__)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    return pwd_context.hash(plain_password)


def seed_users(db: Session) -> dict[str, int]:
    """Create demo coordinator (standard) and approver accounts if missing."""
    settings = get_settings()
    demo_users = [
        {
            "email": settings.demo_coordinator_email,
            "full_name": "Demo Coordinator",
            "password": settings.demo_coordinator_password,
            "role": "standard",
        },
        {
            "email": settings.demo_approver_email,
            "full_name": "Lead Coordinator (Approver)",
            "password": settings.demo_approver_password,
            "role": "approver",
        },
    ]

    created = 0
    for item in demo_users:
        existing = db.execute(select(User).where(User.email == item["email"])).scalar_one_or_none()
        if existing is None:
            db.add(
                User(
                    email=item["email"],
                    full_name=item["full_name"],
                    hashed_password=hash_password(item["password"]),
                    role=item["role"],
                    is_active=True,
                )
            )
            created += 1

    db.commit()
    return {"users_created": created, "users_checked": len(demo_users)}


def seed_synthetic_patients(db: Session, count: int = 200, seed: int = 42) -> dict[str, int]:
    """Generate (if needed) and idempotently insert synthetic patient profiles."""
    from pipelines.generate_synthetic import generate_patients

    patients_data = generate_patients(count=count, seed=seed)
    coordinator = db.execute(select(User).where(User.role == "standard")).scalars().first()
    owner_id = coordinator.id if coordinator else None

    created = 0
    for item in patients_data:
        existing = db.execute(
            select(Patient).where(Patient.external_code == item["external_code"])
        ).scalar_one_or_none()
        if existing is None:
            db.add(
                Patient(
                    external_code=item["external_code"],
                    display_name=item["display_name"],
                    age=item["age"],
                    sex=item["sex"],
                    diagnoses=item["diagnoses"],
                    current_medications=item["current_medications"],
                    city=item["city"],
                    country=item["country"],
                    latitude=item["latitude"],
                    longitude=item["longitude"],
                    lab_flags=item["lab_flags"],
                    is_synthetic=True,
                    created_by=owner_id,
                )
            )
            created += 1

    db.commit()
    return {"patients_created": created, "patients_checked": len(patients_data)}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with SessionLocal() as db:
        u_stats = seed_users(db)
        p_stats = seed_synthetic_patients(db)
        logger.info("Seed complete: %s | %s", u_stats, p_stats)
    # Also ensure sample JSON path is noted if operator runs offline
    sample_path = Path("pipelines/data_sample/sample_studies.json")
    if sample_path.exists():
        logger.info(
            "Next step: load trials via `python -m pipelines.run_pipeline --sample --load-db` (or `--all`)."
        )


if __name__ == "__main__":
    main()
