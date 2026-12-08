"""Shared test setup. Tests use their own database, smartdesk_test, which is
wiped between tests. Your normal data is never touched."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.config import Settings
from app.main import create_app
from app.models import Role, User
from tests.fake_ai import FakeAi

TEST_DB = "smartdesk_test"
PASSWORD = "Test-password-123"
HEADERS = {"X-Requested-With": "smartdesk"}


def alembic_config(url) -> Config:
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = url
    return config


@pytest.fixture(scope="session")
def test_settings(tmp_path_factory) -> Settings:
    config = Settings(
        postgres_db=TEST_DB,
        cookie_secure=False,
        upload_dir=tmp_path_factory.mktemp("uploads"),
        max_upload_mb=1,
        # Off here so tests do not depend on this PC; test_scanning.py turns it on.
        malware_scan="off",
        ai_worker=False,  # tests run the AI worker by hand (tests/test_ai.py: work)
        complaints_per_hour=0,  # test_hardening.py turns the limit on
    )
    admin = create_engine(Settings().database_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {TEST_DB}"))
    admin.dispose()
    command.upgrade(alembic_config(config.database_url), "head")
    return config


@pytest.fixture
def app(test_settings):
    for leftover in test_settings.upload_path.glob("*"):
        leftover.unlink()
    application = create_app(test_settings)
    with application.state.engine.begin() as connection:
        connection.execute(
            text("TRUNCATE ai_drafts, solution_chunks, outbox_events, notifications, solution_files, solution_versions, solutions, contacts, team_members, complaint_history, complaint_comments, attachments, complaints, sessions, audit_log, users "
            "RESTART IDENTITY CASCADE")
        )
    yield application
    application.state.engine.dispose()


@pytest.fixture(autouse=True)
def fake_ai(request, monkeypatch):
    """Every test talks to a fake AI, except tests marked real_ai (see test_ai_real.py)."""
    if request.node.get_closest_marker("real_ai"):
        return None
    return FakeAi().install(monkeypatch)


@pytest.fixture
def db(app):
    with Session(app.state.engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture(scope="session")
def password_hash() -> str:
    return hash_password(PASSWORD)


@pytest.fixture
def make_user(db, password_hash):
    def make(
        username: str, role: Role = Role.EMPLOYEE, active: bool = True, department: str | None = None
    ) -> User:
        user = User(
            username=username,
            full_name=username.title(),
            department=department,
            role=role,
            active=active,
            password_hash=password_hash,
        )
        db.add(user)
        db.commit()
        return user

    return make


@pytest.fixture
def new_client(app):
    return lambda: TestClient(app, headers=HEADERS)


@pytest.fixture
def signed_in(new_client, make_user):
    def sign_in(
        username: str, role: Role = Role.EMPLOYEE, department: str | None = None
    ) -> TestClient:
        make_user(username, role, department=department)
        client = new_client()
        response = client.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD})
        assert response.status_code == 200, response.text
        return client

    return sign_in
