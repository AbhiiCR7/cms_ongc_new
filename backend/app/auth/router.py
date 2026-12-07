"""POST /api/v1/auth/login, POST /api/v1/auth/logout, GET /api/v1/auth/me"""

from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import audit
from app.auth.deps import current_user
from app.auth.sessions import COOKIE_NAME, end_session, start_session
from app.config import Settings
from app.db import get_db
from app.errors import ApiError
from app.models import AuditLog, User
from app.schemas import LoginIn, UserOut

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def too_many_failures(db: Session, username: str, config: Settings) -> bool:
    last_success = db.scalar(
        select(func.coalesce(func.max(AuditLog.id), 0)).where(
            AuditLog.actor_username == username, AuditLog.action == "auth.login"
        )
    )
    failures = db.scalar(
        select(func.count()).where(
            AuditLog.actor_username == username,
            AuditLog.action == "auth.login_failed",
            AuditLog.id > last_success,
            AuditLog.at > func.now() - timedelta(minutes=config.login_window_minutes),
        )
    )
    return failures >= config.login_max_failures


@router.post("/login", response_model=UserOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    config: Settings = request.app.state.settings
    # Attempts for one username wait their turn, so parallel guessing
    # cannot slip past the limit.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:name))"), {"name": body.username})

    if too_many_failures(db, body.username, config):
        audit.record(db, request, "auth.login_blocked", username=body.username)
        db.commit()
        raise ApiError(429, "too_many_attempts", "Too many attempts. Try again later.")

    user = request.app.state.auth_provider.authenticate(db, body.username, body.password)
    if user is None:
        audit.record(db, request, "auth.login_failed", username=body.username)
        db.commit()
        # Same message for unknown user, wrong password and deactivated account.
        raise ApiError(401, "invalid_login", "Wrong username or password.")

    old_token = request.cookies.get(COOKIE_NAME)
    if old_token:
        end_session(db, old_token)
    token = start_session(db, user, config)
    audit.record(db, request, "auth.login", actor=user)
    db.commit()
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=config.session_hours * 3600,
        httponly=True,  # page scripts cannot read it
        samesite="strict",  # other websites cannot send it
        secure=config.cookie_secure,
        path="/",
    )
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    end_session(db, request.cookies[COOKIE_NAME])
    audit.record(db, request, "auth.logout", actor=user)
    db.commit()
    response = Response(status_code=204)
    response.delete_cookie(COOKIE_NAME, path="/")
    return response


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user
