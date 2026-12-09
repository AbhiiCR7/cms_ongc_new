"""Day 10: the backend serves the built website on the office PC (app/web.py),
and the first super admin of a new install (scripts/create_admin.py)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.main import create_app
from app.models import AuditLog, Role
from scripts import create_admin
from tests.conftest import HEADERS


@pytest.fixture
def dist(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>SmartDesk</title>")
    (tmp_path / "assets" / "index-abc123.js").write_text("console.log(1)")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    (tmp_path.parent / "secret.txt").write_text("not for the web")
    return tmp_path


@pytest.fixture
def site(test_settings, dist):
    config = test_settings.model_copy(update={"web_dist": dist})
    with TestClient(create_app(config), base_url="https://testserver") as client:
        yield client


def test_off_by_default_so_development_is_unchanged(test_settings):
    assert test_settings.web_dist is None
    assert Settings(web_dist="").web_dist is None
    with TestClient(create_app(test_settings)) as client:
        assert client.get("/").status_code == 404
        assert "Content-Security-Policy" not in client.get("/api/v1/health").headers


def test_home_page_and_deep_links_get_the_website(site):
    for path in ["/", "/complaints/12", "/admin/solutions"]:
        response = site.get(path)
        assert response.status_code == 200
        assert "SmartDesk" in response.text
        assert response.headers["Cache-Control"] == "no-cache"


def test_assets_are_cached_for_a_year(site):
    response = site.get("/assets/index-abc123.js")
    assert response.status_code == 200
    assert "immutable" in response.headers["Cache-Control"]
    assert site.get("/assets/missing.js").status_code == 404


def test_a_file_in_the_top_folder_is_served(site):
    assert site.get("/favicon.svg").text == "<svg/>"


def test_files_outside_the_folder_are_not_served(site):
    for path in ["/../secret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt"]:
        assert "not for the web" not in site.get(path).text


def test_the_api_still_answers_and_unknown_api_paths_stay_json(site):
    assert site.get("/api/v1/health").json()["status"] == "ok"
    response = site.get("/api/v1/no-such-thing")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")


def test_security_headers_on_every_response(site):
    for path in ["/", "/assets/index-abc123.js", "/api/v1/health"]:
        headers = site.get(path).headers
        assert "default-src 'self'" in headers["Content-Security-Policy"]
        assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
        assert headers["X-Frame-Options"] == "DENY"
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["Referrer-Policy"] == "no-referrer"
        assert headers["Strict-Transport-Security"] == "max-age=31536000"


def test_a_folder_without_index_html_stops_the_start(test_settings, tmp_path):
    with pytest.raises(RuntimeError, match="index.html"):
        create_app(test_settings.model_copy(update={"web_dist": tmp_path}))


# The first super admin on a new install (scripts/create_admin.py).

def test_first_super_admin_is_created_hashed_audited_and_can_sign_in(app, db):
    assert create_admin.problem(db, "itboss", "Test IT Boss", "Long-password-1") is None
    user = create_admin.create(db, "itboss", "Test IT Boss", "Long-password-1")
    assert user.role == Role.SUPER_ADMIN.value
    assert "Long-password-1" not in user.password_hash
    entry = db.scalar(select(AuditLog).where(AuditLog.target_id == user.id))
    assert entry.action == "user.create" and entry.actor_username == "install"
    with TestClient(app, headers=HEADERS) as client:
        response = client.post(
            "/api/v1/auth/login", json={"username": "itboss", "password": "Long-password-1"}
        )
        assert response.status_code == 200


def test_a_second_super_admin_cannot_be_made_with_the_script(app, db, make_user):
    make_user("boss", Role.SUPER_ADMIN)
    assert "already exists" in create_admin.problem(db, "other", "Other", "Long-password-1")


def test_create_admin_refuses_bad_input(app, db, make_user):
    make_user("taken")
    assert "taken" in create_admin.problem(db, "taken", "Name", "Long-password-1")
    assert "User name" in create_admin.problem(db, "bad name!", "Name", "Long-password-1")
    assert "Password" in create_admin.problem(db, "fine", "Name", "short")
    assert "Full name" in create_admin.problem(db, "fine", "", "Long-password-1")
