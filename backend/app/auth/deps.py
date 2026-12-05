"""Permission checks that endpoints depend on."""

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.auth.sessions import COOKIE_NAME, user_for_token
from app.db import get_db
from app.errors import ApiError
from app.models import Role, User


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
