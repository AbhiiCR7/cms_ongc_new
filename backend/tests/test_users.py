import pytest
from sqlalchemy import select

from app.models import AuditLog, Role
from tests.conftest import PASSWORD

NEW_USER = {
    "username": "New.User",
    "full_name": "New User",
    "department": "SPIC",
    "password": "A-long-password-1",
    "role": "employee",
}


def test_super_admin_creates_a_user_who_can_sign_in(signed_in, new_client, db):
    admin = signed_in("boss", Role.SUPER_ADMIN)
    created = admin.post("/api/v1/users", json=NEW_USER)
    assert created.status_code == 201
    assert created.json()["username"] == "new.user"
    assert "password" not in created.text
    response = new_client().post(
        "/api/v1/auth/login", json={"username": "new.user", "password": NEW_USER["password"]}
    )
    assert response.status_code == 200
    assert "user.create" in db.scalars(select(AuditLog.action)).all()


@pytest.mark.parametrize("role", [r for r in Role if r != Role.SUPER_ADMIN])
def test_other_roles_are_forbidden(signed_in, role):
    client = signed_in("person", role)
    assert client.get("/api/v1/users").status_code == 403
    assert client.post("/api/v1/users", json=NEW_USER).status_code == 403
    assert client.patch("/api/v1/users/1", json={"role": "super_admin"}).status_code == 403


def test_signed_out_visitors_are_refused(new_client):
    client = new_client()
    assert client.get("/api/v1/users").status_code == 401
    assert client.get("/api/v1/issue-types").status_code == 401


@pytest.mark.parametrize(
    "bad",
    [
        {"password": "short"},
        {"role": "king"},
        {"username": "has space"},
        {"full_name": "   "},
        {"surprise": True},
    ],
)
def test_bad_new_users_are_rejected(signed_in, bad):
    admin = signed_in("boss", Role.SUPER_ADMIN)
    assert admin.post("/api/v1/users", json={**NEW_USER, **bad}).status_code == 422


def test_duplicate_username_is_a_conflict(signed_in):
    admin = signed_in("boss", Role.SUPER_ADMIN)
    assert admin.post("/api/v1/users", json=NEW_USER).status_code == 201
    assert admin.post("/api/v1/users", json=NEW_USER).status_code == 409


@pytest.mark.parametrize(
    "change", [{"active": False}, {"role": "approver"}, {"password": "Another-password-9"}]
)
def test_important_changes_sign_the_user_out(signed_in, change):
    admin = signed_in("boss", Role.SUPER_ADMIN)
    person = signed_in("person")
    user_id = person.get("/api/v1/auth/me").json()["id"]
    assert admin.patch(f"/api/v1/users/{user_id}", json=change).status_code == 200
    assert person.get("/api/v1/auth/me").status_code == 401


def test_admin_cannot_lock_themselves_out(signed_in):
    admin = signed_in("boss", Role.SUPER_ADMIN)
    own_id = admin.get("/api/v1/auth/me").json()["id"]
    assert admin.patch(f"/api/v1/users/{own_id}", json={"active": False}).status_code == 409
    assert admin.patch(f"/api/v1/users/{own_id}", json={"role": "employee"}).status_code == 409
    assert admin.patch(f"/api/v1/users/{own_id}", json={"full_name": "Boss"}).status_code == 200


def test_unknown_user_and_empty_values(signed_in):
    admin = signed_in("boss", Role.SUPER_ADMIN)
    assert admin.patch("/api/v1/users/999", json={"active": True}).status_code == 404
    assert admin.patch("/api/v1/users/99999999999", json={"active": True}).status_code == 404
    assert admin.patch("/api/v1/users/1", json={"role": None}).status_code == 422


def test_user_list_is_paged(signed_in, make_user):
    admin = signed_in("boss", Role.SUPER_ADMIN)
    for number in range(3):
        make_user(f"user{number}")
    page = admin.get("/api/v1/users?page=2&page_size=3").json()
    assert page["total"] == 4 and len(page["items"]) == 1
    assert PASSWORD not in str(page) and "password_hash" not in str(page)
