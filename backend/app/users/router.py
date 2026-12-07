"""GET/POST /api/v1/users and PATCH /api/v1/users/{id}: super admin only."""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.auth.deps import require_permission
from app.auth.passwords import hash_password
from app.auth.sessions import end_all_sessions
from app.db import get_db
from app.errors import ApiError
from app.models import Role, User
from app.schemas import UserCreate, UserOut, UserPage, UserUpdate

router = APIRouter(prefix="/api/v1/users", tags=["users"])
super_admin = require_permission("users.manage")


@router.get("", response_model=UserPage)
def list_users(
    page: int = Query(1, ge=1, le=10_000),
    page_size: int = Query(20, ge=1, le=100),
    _: User = Depends(super_admin),
    db: Session = Depends(get_db),
):
    total = db.scalar(select(func.count()).select_from(User))
    items = db.scalars(
        select(User).order_by(User.username).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("", response_model=UserOut, status_code=201)
def create_user(
    body: UserCreate,
    request: Request,
    admin: User = Depends(super_admin),
    db: Session = Depends(get_db),
):
    user = User(
        **body.model_dump(exclude={"password"}),
        password_hash=hash_password(body.password),
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        raise ApiError(409, "username_taken", "That username already exists.") from None
    audit.record(
        db, request, "user.create", actor=admin, target_type="user", target_id=user.id,
        detail={"role": user.role},
    )
    db.commit()
    db.refresh(user)
    return user


def keep_one_super_admin(db: Session, leaving: User) -> None:
    """Never leave the system without an active super admin.
    The rows are locked first, so two admins removing each other at the same
    moment cannot both succeed."""
    others = db.scalars(
        select(User.id)
        .where(User.role == Role.SUPER_ADMIN, User.active, User.id != leaving.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    if not others:
        raise ApiError(
            409, "last_super_admin", "At least one active super admin must remain."
        )


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    body: UserUpdate,
    request: Request,
    admin: User = Depends(super_admin),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id) if 0 < user_id < 2**31 else None
    if user is None:
        raise ApiError(404, "not_found", "User not found.")
    changes = body.model_dump(exclude_unset=True)
    if user.id == admin.id and (
        changes.get("active") is False or changes.get("role", user.role) != user.role
    ):
        raise ApiError(409, "own_account", "You cannot deactivate or demote yourself.")

    leaves_super_admin = user.role == Role.SUPER_ADMIN and user.active and (
        changes.get("active") is False or changes.get("role", user.role) != Role.SUPER_ADMIN
    )
    if leaves_super_admin:
        keep_one_super_admin(db, user)

    password = changes.pop("password", None)
    if password:
        user.password_hash = hash_password(password)
    for name, value in changes.items():
        setattr(user, name, value)
    # A new password, role or deactivation signs the user out everywhere.
    if password or "role" in changes or changes.get("active") is False:
        end_all_sessions(db, user.id)
    audit.record(
        db, request, "user.update", actor=admin, target_type="user", target_id=user.id,
        detail={**changes, **({"password": "changed"} if password else {})},
    )
    db.commit()
    return user
