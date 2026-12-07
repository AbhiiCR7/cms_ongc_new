"""Creates one fake user per role. Run from the backend folder:

    .venv\\Scripts\\python -m scripts.seed

The password is SEED_PASSWORD from .env. Existing users are left unchanged.
"""

import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.config import settings
from app.db import make_engine
from app.models import Contact, Role, User

FAKE_USERS = [
    ("superadmin", "Test Super Admin", "IT", Role.SUPER_ADMIN),
    ("hwadmin", "Test Hardware Admin", "IT", Role.HARDWARE_ADMIN),
    ("swadmin", "Test Software Admin", "IT", Role.SOFTWARE_ADMIN),
    ("approver", "Test Approver", "IT", Role.APPROVER),
    ("spicuser", "Test SPIC User", "SPIC", Role.EMPLOYEE),
    ("gguser", "Test G&G User", "G&G", Role.EMPLOYEE),
]


# Fake Contact Us lines (the super admin edits the real ones on screen).
FAKE_CONTACTS = [
    ("Test Hardware Admin", "Hardware support", "hwadmin@example.invalid", "000-0000-01", 1),
    ("Test Software Admin", "Software support", "swadmin@example.invalid", "000-0000-02", 2),
    ("Test Super Admin", "System administrator", "superadmin@example.invalid", "000-0000-03", 3),
]


def seed(db: Session, password: str) -> list[str]:
    created = []
    for username, full_name, department, role in FAKE_USERS:
        if db.scalar(select(User).where(User.username == username)):
            continue
        db.add(
            User(
                username=username,
                full_name=full_name,
                department=department,
                role=role,
                password_hash=hash_password(password),
            )
        )
        created.append(username)
    if db.scalar(select(Contact.id).limit(1)) is None:
        for name, position, email, phone, order in FAKE_CONTACTS:
            db.add(Contact(name=name, position=position, email=email, phone=phone, sort_order=order))
    db.commit()
    return created


def main() -> int:
    password = settings.seed_password.get_secret_value()
    if len(password) < 10:
        print("Set SEED_PASSWORD in .env (at least 10 characters) and run again.")
        return 1
    with Session(make_engine(settings)) as db:
        created = seed(db, password)
    print("Created:", ", ".join(created) if created else "nothing (users already exist)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
