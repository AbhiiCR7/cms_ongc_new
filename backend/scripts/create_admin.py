"""Creates the first super admin on a new install (Day 10). Run from the backend folder:

    .venv\\Scripts\\python -m scripts.create_admin

It asks for a user name, full name and password (typed twice, not shown). The super admin
then creates everyone else on screen (Users page). Refused once a super admin exists,
so it cannot be used later to slip in an extra account.
"""

import getpass
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.config import settings
from app.db import make_engine
from app.models import AuditLog, Role, User

MIN_PASSWORD = 10  # same as NewPassword in app/schemas.py


def problem(db: Session, username: str, full_name: str, password: str) -> str | None:
    if db.scalar(select(User.id).where(User.role == Role.SUPER_ADMIN.value).limit(1)):
        return "A super admin already exists. Sign in as them and add users on the Users page."
    if not username or len(username) > 50 or not username.replace(".", "").replace("_", "").isalnum():
        return "User name: 1 to 50 letters or digits (dots and underscores allowed)."
    if db.scalar(select(User.id).where(User.username == username)):
        return f"The user name {username} is taken."
    if not full_name or len(full_name) > 100:
        return "Full name: 1 to 100 characters."
    if not MIN_PASSWORD <= len(password) <= 128:
        return f"Password: {MIN_PASSWORD} to 128 characters."
    return None


def create(db: Session, username: str, full_name: str, password: str, department: str = "IT") -> User:
    user = User(
        username=username,
        full_name=full_name,
        department=department,
        role=Role.SUPER_ADMIN.value,
        password_hash=hash_password(password),
    )
    db.add(user)
    db.flush()
    db.add(
        AuditLog(
            action="user.create",
            actor_username="install",
            target_type="user",
            target_id=user.id,
            detail={"role": user.role, "by": "scripts.create_admin"},
        )
    )
    db.commit()
    return user


def main() -> int:
    username = input("User name of the first super admin: ").strip().lower()
    full_name = input("Full name: ").strip()
    password = getpass.getpass("Password (at least 10 characters, not shown): ")
    if password != getpass.getpass("Same password again: "):
        print("The two passwords differ. Nothing was created.")
        return 1
    with Session(make_engine(settings)) as db:
        reason = problem(db, username, full_name, password)
        if reason:
            print(reason, "Nothing was created.")
            return 1
        create(db, username, full_name, password)
    print(f"Created super admin {username}. Sign in on the website and add the other users.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
