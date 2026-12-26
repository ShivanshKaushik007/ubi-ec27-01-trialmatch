"""Audit logging service for immutable tracking of approvals, rejections, and changes."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from backend.app.models.entities import AuditLog, User


def record_audit_event(
    db: Session,
    *,
    entity_type: str,
    entity_id: int,
    action: str,
    actor: User,
    old_status: str | None = None,
    new_status: str | None = None,
    notes: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an audit_log row inside the caller's DB transaction (atomic commit)."""
    entry = AuditLog(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        old_status=old_status,
        new_status=new_status,
        actor_user_id=actor.id,
        actor_email=actor.email,
        notes=notes,
        metadata_json=metadata or {},
    )
    db.add(entry)
    return entry
