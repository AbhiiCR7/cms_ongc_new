"""Permanent record of who did what. Rows are added, never changed."""

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import AuditLog, User


def record(
    db: Session,
    request: Request,
    action: str,
    *,
    actor: User | None = None,
    username: str | None = None,
    target_type: str | None = None,
    target_id: int | None = None,
    detail: dict | None = None,
) -> None:
    """Adds the entry to the current transaction; the caller commits."""
    db.add(
        AuditLog(
            action=action,
            actor_id=actor.id if actor else None,
            actor_username=actor.username if actor else username,
            target_type=target_type,
            target_id=target_id,
            detail=detail,
            ip=request.client.host[:45] if request.client else None,
        )
    )
