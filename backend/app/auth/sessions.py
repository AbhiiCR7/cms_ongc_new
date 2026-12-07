"""Server-side sessions. The browser holds a random token; we store its hash."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import User, UserSession

COOKIE_NAME = "smartdesk_session"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(db: Session, user: User, config: Settings) -> str:
    now = datetime.now(UTC)
    db.execute(delete(UserSession).where(UserSession.expires_at <= now))
    token = secrets.token_urlsafe(32)
    db.add(
        UserSession(
            token_hash=_hash(token),
            user_id=user.id,
            last_seen_at=now,
            expires_at=now + timedelta(hours=config.session_hours),
        )
    )
    return token


def user_for_token(
    db: Session, token: str, config: Settings, *, touch: bool = True
) -> User | None:
    """touch=False only checks: an open live connection is not activity, so it
    must not keep an idle session alive."""
    now = datetime.now(UTC)
    session = db.scalar(select(UserSession).where(UserSession.token_hash == _hash(token)))
    if session is None:
        return None
    idle_limit = timedelta(minutes=config.session_idle_minutes)
    if session.expires_at <= now or now - session.last_seen_at > idle_limit:
        return None
    user = session.user
    if not user.active:
        return None
    if touch and now - session.last_seen_at > timedelta(minutes=1):
        session.last_seen_at = now
        db.commit()
    return user


def end_session(db: Session, token: str) -> None:
    db.execute(delete(UserSession).where(UserSession.token_hash == _hash(token)))


def end_all_sessions(db: Session, user_id: int) -> None:
    db.execute(delete(UserSession).where(UserSession.user_id == user_id))
