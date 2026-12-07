from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.exc import DBAPIError

from app.auth.passwords import hash_password, verify_password
from app.models import AuditLog, Role, User, UserSession
from tests.conftest import PASSWORD


def login(client, username, password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"username": username, "password": password})


def test_password_is_hashed_and_salted():
    first, second = hash_password("same-password"), hash_password("same-password")
    assert "same-password" not in first
    assert first != second
    assert verify_password("same-password", first)
    assert not verify_password("other-password", first)
    assert not verify_password("same-password", "broken-value")


def test_new_hashes_are_argon2id():
    assert hash_password("a-long-password").startswith("$argon2id$")


def old_scrypt_hash(password: str) -> str:
    import base64
    import hashlib

    salt = b"0123456789abcdef"
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=5, dklen=32)
    parts = ["scrypt", "16384", "8", "5", *(base64.b64encode(x).decode() for x in (salt, digest))]
    return "$".join(parts)


def test_old_scrypt_hash_still_works_and_is_upgraded_at_login(new_client, make_user, db):
    from sqlalchemy import select

    from app.models import User
    from tests.conftest import PASSWORD

    user = make_user("legacy")
    user.password_hash = old_scrypt_hash(PASSWORD)
    db.commit()
    assert verify_password(PASSWORD, user.password_hash)
    assert not verify_password("wrong-password-1", user.password_hash)

    client = new_client()
    response = client.post("/api/v1/auth/login", json={"username": "legacy", "password": PASSWORD})
    assert response.status_code == 200
    db.expire_all()
    stored = db.scalar(select(User.password_hash).where(User.username == "legacy"))
    assert stored.startswith("$argon2id$")
    assert verify_password(PASSWORD, stored)


@pytest.mark.parametrize("role", list(Role))
def test_every_role_can_sign_in(signed_in, role):
    client = signed_in("person", role)
    assert client.get("/api/v1/auth/me").json()["role"] == role


def test_login_sets_protected_cookie_and_hides_hash(new_client, make_user):
    make_user("asha")
    response = login(new_client(), "  ASHA ")
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert "password" not in response.text


def test_stored_session_is_not_the_cookie_value(signed_in, db):
    client = signed_in("asha")
    assert db.scalar(select(UserSession.token_hash)) != client.cookies["smartdesk_session"]


@pytest.mark.parametrize(
    ("username", "password"),
    [("asha", "wrong-password"), ("nobody", PASSWORD), ("gone", PASSWORD)],
)
def test_bad_logins_look_identical(new_client, make_user, username, password):
    make_user("asha")
    make_user("gone", active=False)
    response = login(new_client(), username, password)
    assert response.status_code == 401
    error = response.json()["error"]
    error.pop("request_id")  # different for every request
    assert error == {"code": "invalid_login", "message": "Wrong username or password."}


def test_too_many_failures_block_even_the_right_password(new_client, make_user):
    make_user("asha")
    make_user("ravi")
    client = new_client()
    for _ in range(5):
        assert login(client, "asha", "wrong").status_code == 401
    assert login(client, "asha").status_code == 429
    assert login(client, "ravi").status_code == 200  # others are unaffected


def test_success_resets_the_failure_count(new_client, make_user):
    make_user("asha")
    client = new_client()
    for _ in range(4):
        login(client, "asha", "wrong")
    assert login(client, "asha").status_code == 200
    for _ in range(4):
        assert login(client, "asha", "wrong").status_code == 401


def test_logout_ends_the_session_on_the_server(signed_in, new_client):
    client = signed_in("asha")
    token = client.cookies["smartdesk_session"]
    assert client.post("/api/v1/auth/logout").status_code == 204
    thief = new_client()
    thief.cookies.set("smartdesk_session", token)
    assert thief.get("/api/v1/auth/me").status_code == 401


@pytest.mark.parametrize(
    "change",
    [
        {"expires_at": datetime.now(UTC) - timedelta(seconds=1)},
        {"last_seen_at": datetime.now(UTC) - timedelta(hours=2)},
    ],
)
def test_old_sessions_stop_working(signed_in, db, change):
    client = signed_in("asha")
    db.execute(update(UserSession).values(**change))
    db.commit()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_deactivation_stops_an_open_session(signed_in, db):
    client = signed_in("asha")
    db.execute(update(User).values(active=False))
    db.commit()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_changes_need_the_app_header(app, make_user):
    make_user("asha")
    response = TestClient(app).post(
        "/api/v1/auth/login", json={"username": "asha", "password": PASSWORD}
    )
    assert response.status_code == 403


def test_invalid_input_never_echoes_the_password(new_client):
    response = new_client().post("/api/v1/auth/login", json={"password": "my-secret-text"})
    assert response.status_code == 422
    assert "my-secret-text" not in response.text


def test_audit_log_records_logins_and_cannot_be_edited(signed_in, db):
    signed_in("asha")
    assert db.scalars(select(AuditLog.action)).all() == ["auth.login"]
    for statement in ("UPDATE audit_log SET action = 'x'", "DELETE FROM audit_log"):
        with pytest.raises(DBAPIError):
            db.execute(text(statement))
        db.rollback()
