import pytest
from sqlalchemy import select

from app.complaints.classify import guess_team
from app.models import AuditLog, Complaint, Role


def type_id(client, name: str) -> int:
    return next(t["id"] for t in client.get("/api/v1/issue-types").json() if t["name"] == name)


def raise_complaint(client, issue_type: str = "Omega", description: str = "Licence error"):
    response = client.post(
        "/api/v1/complaints",
        json={"issue_type_id": type_id(client, issue_type), "description": description},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_employee_raises_a_complaint(signed_in, db):
    client = signed_in("asha")
    body = raise_complaint(client, "Paradigm", "  Paradigm crashes on start  ")
    assert body["id"] == 1
    assert body["status"] == "NEW"
    assert body["team"] == "software"
    assert body["description"] == "Paradigm crashes on start"
    assert body["user"]["full_name"] == "Asha"
    assert body["issue_type"]["name"] == "Paradigm"
    assert body["files"] == [] and body["remark"] is None and body["action_by"] is None
    assert "complaint.create" in db.scalars(select(AuditLog.action)).all()


def test_hardware_type_goes_to_hardware_team(signed_in):
    assert raise_complaint(signed_in("asha"), "Hardware", "Mouse")["team"] == "hardware"


@pytest.mark.parametrize(
    ("description", "team"),
    [
        ("My desktop computer is not starting", "hardware"),
        ("The printer shows a paper jam and the toner is low", "hardware"),
        ("Outlook password error after the Windows update", "software"),
        ("I need help please", "uncertain"),
        ("Keyboard and software both", "uncertain"),
    ],
)
def test_other_type_is_guessed_from_words(description, team):
    assert guess_team(description) == team


def test_other_type_uses_the_guess(signed_in):
    body = raise_complaint(signed_in("asha"), "Other", "Monitor shows no display")
    assert body["team"] == "hardware"
    assert body["issue_type"]["name"] == "Other"


@pytest.mark.parametrize(
    "bad",
    [
        {"description": "   "},
        {"description": "x" * 5001},
        {"issue_type_id": 999},
        {"issue_type_id": 0},
        {"surprise": 1},
    ],
)
def test_bad_complaints_are_rejected(signed_in, bad):
    client = signed_in("asha")
    body = {"issue_type_id": type_id(client, "Omega"), "description": "Text", **bad}
    response = client.post("/api/v1/complaints", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["details"]


def test_inactive_issue_type_is_rejected(signed_in, db):
    from app.models import IssueType

    client = signed_in("asha")
    omega = db.scalar(select(IssueType).where(IssueType.name == "Omega"))
    omega.active = False
    db.commit()
    try:
        response = client.post(
            "/api/v1/complaints", json={"issue_type_id": omega.id, "description": "Text"}
        )
        assert response.status_code == 422
        assert response.json()["error"]["details"][0]["field"] == "issue_type_id"
    finally:
        omega.active = True
        db.commit()


def test_employees_see_only_their_own_complaints(signed_in):
    asha, ravi = signed_in("asha"), signed_in("ravi")
    mine = raise_complaint(asha)
    raise_complaint(ravi, description="Ravi's problem")
    page = asha.get("/api/v1/complaints").json()
    assert page["total"] == 1
    assert [c["id"] for c in page["items"]] == [mine["id"]]
    assert ravi.get(f"/api/v1/complaints/{mine['id']}").status_code == 404


def test_missing_and_forbidden_look_the_same(signed_in):
    asha, ravi = signed_in("asha"), signed_in("ravi")
    mine = raise_complaint(asha)
    hidden = ravi.get(f"/api/v1/complaints/{mine['id']}")
    missing = ravi.get("/api/v1/complaints/999")
    huge = ravi.get("/api/v1/complaints/99999999999")
    assert hidden.status_code == missing.status_code == huge.status_code == 404
    # Identical apart from the per-request id.
    strip = lambda r: {k: v for k, v in r.json()["error"].items() if k != "request_id"}  # noqa: E731
    assert strip(hidden) == strip(missing)


def test_admins_see_their_team_and_shared_complaints(signed_in):
    employee = signed_in("asha")
    hardware = raise_complaint(employee, "Hardware", "Printer jam")["id"]
    software = raise_complaint(employee, "HRS", "Leave screen error")["id"]
    shared = raise_complaint(employee, "Other", "Please help")["id"]
    seen = {
        role: {c["id"] for c in signed_in(role.value, role).get("/api/v1/complaints").json()["items"]}
        for role in (Role.HARDWARE_ADMIN, Role.SOFTWARE_ADMIN, Role.SUPER_ADMIN)
    }
    assert seen[Role.HARDWARE_ADMIN] == {hardware, shared}
    assert seen[Role.SOFTWARE_ADMIN] == {software, shared}
    assert seen[Role.SUPER_ADMIN] == {hardware, software, shared}
    software_admin = signed_in("sw2", Role.SOFTWARE_ADMIN)
    assert software_admin.get(f"/api/v1/complaints/{hardware}").status_code == 404


def test_approver_cannot_list_complaints(signed_in):
    assert signed_in("appr", Role.APPROVER).get("/api/v1/complaints").status_code == 403


def test_signed_out_visitors_are_refused(new_client):
    client = new_client()
    assert client.get("/api/v1/complaints").status_code == 401
    assert client.post("/api/v1/complaints", json={}).status_code == 401
    assert client.get("/api/v1/files/1").status_code == 401


def test_list_is_newest_first_and_paged(signed_in, db):
    client = signed_in("asha")
    ids = [raise_complaint(client, description=f"Problem {n}")["id"] for n in range(3)]
    page = client.get("/api/v1/complaints?page=1&page_size=2").json()
    assert page["total"] == 3
    assert [c["id"] for c in page["items"]] == ids[::-1][:2]
    assert client.get("/api/v1/complaints?page_size=101").status_code == 422
    assert db.scalar(select(Complaint).where(Complaint.id == ids[0])).user_id == 1
