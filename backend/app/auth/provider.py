"""Where identities are checked.

Company domain login (LDAPS) can be added later as another provider with the
same authenticate() method, without touching the rest of the system.
"""

from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password, needs_upgrade, verify_password
from app.models import User


class AuthProvider(Protocol):
    def authenticate(self, db: Session, username: str, password: str) -> User | None: ...


class LocalAuthProvider:
    def __init__(self) -> None:
        # Checked when the username does not exist, so both cases take equally long.
        self._dummy_hash = hash_password("not-a-real-password")

    def authenticate(self, db: Session, username: str, password: str) -> User | None:
        user = db.scalar(select(User).where(User.username == username))
        matches = verify_password(password, user.password_hash if user else self._dummy_hash)
        if not (user and matches and user.active):
            return None
        if needs_upgrade(user.password_hash):
            # Old scrypt hash: replace it now that we hold the real password.
            user.password_hash = hash_password(password)
            db.flush()
        return user
