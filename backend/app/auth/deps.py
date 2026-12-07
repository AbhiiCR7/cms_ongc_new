"""Permission checks that endpoints depend on."""

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.sessions import COOKIE_NAME, user_for_token
from app.db import get_db
from app.errors import ApiError
from app.models import Role, RolePermission, User


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE_NAME)
    user = user_for_token(db, token, request.app.state.settings) if token else None
    if user is None:
        raise ApiError(401, "not_signed_in", "Please sign in.")
    return user


def require_roles(*roles: Role):
    def check(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise ApiError(403, "forbidden", "You cannot do this.")
        return user

    return check


def has_permission(db: Session, user: User, code: str) -> bool:
    """The role's rows in role_permissions decide. Change a row, not the code."""
    return (
        db.scalar(
            select(RolePermission.permission_code).where(
                RolePermission.role == user.role, RolePermission.permission_code == code
            )
        )
        is not None
    )


def require_permission(code: str):
    def check(user: User = Depends(current_user), db: Session = Depends(get_db)) -> User:
        if not has_permission(db, user, code):
            raise ApiError(403, "forbidden", "You cannot do this.")
        return user

    return check
