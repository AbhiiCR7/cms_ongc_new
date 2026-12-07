"""Step-up authentication: for sensitive actions (approving or retiring knowledge) the
person types their password again. A stolen open session alone is not enough.

Wrong attempts are counted like sign-in failures (same limit and time window), so the
password cannot be guessed through this door either.
"""

from datetime import timedelta

from fastapi import Request
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import audit
from app.auth.passwords import verify_password
from app.config import Settings
from app.errors import ApiError
from app.models import AuditLog, User

PROVED = ("auth.login", "auth.stepup")


def confirm_password(db: Session, request: Request, user: User, password: str) -> None:
    config: Settings = request.app.state.settings
    # One attempt at a time per person, so parallel guesses cannot slip past the limit.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:name))"), {"name": user.username})
    last_proof = db.scalar(
        select(func.coalesce(func.max(AuditLog.id), 0)).where(
            AuditLog.actor_username == user.username, AuditLog.action.in_(PROVED)
        )
    )
    failures = db.scalar(
        select(func.count()).where(
            AuditLog.actor_username == user.username,
            AuditLog.action == "auth.stepup_failed",
            AuditLog.id > last_proof,
            AuditLog.at > func.now() - timedelta(minutes=config.login_window_minutes),
        )
    )
    if failures >= config.login_max_failures:
        raise ApiError(429, "too_many_attempts", "Too many attempts. Try again later.")
    if not verify_password(password, user.password_hash):
        audit.record(db, request, "auth.stepup_failed", actor=user)
        db.commit()  # the failure must be kept even though the request fails
        raise ApiError(403, "step_up_failed", "That password is not correct.")
    audit.record(db, request, "auth.stepup", actor=user)
