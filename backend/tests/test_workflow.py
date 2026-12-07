"""Day 4: support staff working on complaints. Status rules, assignment,
remarks, comments, internal notes, history and queue filters."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.complaints.workflow import SYSTEM_ONLY, TRANSITIONS, staff_moves
from app.models import AuditLog, Complaint, Role, Status
from tests.test_complaints import raise_complaint, type_id


@pytest.fixture
def people(signed_in):
    """An employee, both team admins and the super admin, each signed in."""
    return {
        "emp": signed_in("emp"),
        "hw": signed_in("hw", Role.HARDWARE_ADMIN),
        "sw": signed_in("sw", Role.SOFTWARE_ADMIN),
        "super": signed_in("boss", Role.SUPER_ADMIN),
    }


def my_id(client) -> int:
    return client.get("/api/v1/auth/me").json()["id"]


def version_of(client, url: str) -> int:
    """The version the person's screen would show. 1 if they cannot see it at all."""
    response = client.get(url)
    return response.json()["version"] if response.status_code == 200 else 1


def edit(client, url: str, body: dict):
    return client.patch(url, json={"version": version_of(client, url), **body})


def move(client, complaint_id: int, status: str, note: str | None = None):
    url = f"/api/v1/complaints/{complaint_id}"
    body = {"status": status, "version": version_of(client, url)} | ({"note": note} if note else {})
    return client.post(f"{url}/status", json=body)


def walk(client, complaint_id: int, *statuses: str) -> dict:
    for status in statuses:
        response = move(client, complaint_id, status)
        assert response.status_code == 200, response.text
    return response.json()


# ---------- who may change what ----------


def test_owner_sees_no_actions_and_admin_does(people):
    c = raise_complaint(people["emp"])  # Omega: software
    assert c["can_manage"] is False and c["next_statuses"] == []
    seen = people["sw"].get(f"/api/v1/complaints/{c['id']}").json()
    assert seen["can_manage"] is True and seen["next_statuses"] == ["ASSIGNED", "ESCALATED"]


@pytest.mark.parametrize("who", ["emp", "hw"])
def test_others_cannot_change_a_complaint(people, who):
    c = raise_complaint(people["emp"])  # software: the hardware admin cannot even see it
    client = people[who]
    expected = 403 if who == "emp" else 404
    assert edit(client, f"/api/v1/complaints/{c['id']}", {"priority": "high"}).status_code == expected
    assert move(client, c["id"], "ASSIGNED").status_code == expected
    assert client.get(f"/api/v1/complaints/{c['id']}/assignees").status_code == expected


def test_employee_cannot_change_status_even_on_own_complaint(people):
    c = raise_complaint(people["emp"])
    response = move(people["emp"], c["id"], "ASSIGNED")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_approver_cannot_change_complaints(people, signed_in):
    c = raise_complaint(people["emp"])
    approver = signed_in("appr", Role.APPROVER)
    assert edit(approver, f"/api/v1/complaints/{c['id']}", {"priority": "high"}).status_code == 404


def test_unknown_fields_and_nulls_are_rejected(people):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    for body in ({"status": "CLOSED"}, {"priority": None}, {"priority": "urgent"}, {"team": None}):
        assert edit(sw, f"/api/v1/complaints/{c['id']}", body).status_code == 422, body


# ---------- status rules ----------


def test_full_happy_path(people):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    assigned = walk(sw, c["id"], "ASSIGNED")
    assert assigned["action_by"]["full_name"] == "Sw"  # pressing "Take it" assigns yourself
    walk(sw, c["id"], "IN_PROGRESS", "WAITING_FOR_EMPLOYEE", "IN_PROGRESS")
    edit(sw, f"/api/v1/complaints/{c['id']}", {"remark": "Licence server restarted"})
    resolved = walk(sw, c["id"], "RESOLVED")
    assert resolved["resolved_on"] is not None
    assert resolved["next_statuses"] == ["CLOSED", "REOPENED"]
    closed = walk(sw, c["id"], "CLOSED")
    assert closed["next_statuses"] == ["REOPENED"]
    reopened = walk(sw, c["id"], "REOPENED")
    assert reopened["resolved_on"] is None
    # The employee sees the remark on their own complaint.
    mine = people["emp"].get(f"/api/v1/complaints/{c['id']}").json()
    assert mine["remark"] == "Licence server restarted" and mine["status"] == "REOPENED"


ALL = [s.value for s in Status]


@pytest.mark.parametrize(
    "start,target",
    [(s, t) for s in ["NEW", "ASSIGNED", "IN_PROGRESS", "RESOLVED"] for t in ALL
     if t not in staff_moves(s)],
)
def test_forbidden_moves_are_refused(people, db, start, target):
    c = raise_complaint(people["emp"])
    db.execute(update(Complaint).where(Complaint.id == c["id"]).values(status=start))
    db.commit()
    response = move(people["sw"], c["id"], target)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_status_move"
    assert db.scalar(select(Complaint.status).where(Complaint.id == c["id"])) == start


def test_unknown_status_is_invalid_input(people):
    c = raise_complaint(people["emp"])
    assert move(people["sw"], c["id"], "DONE").status_code == 422


def test_resolving_needs_a_remark(people):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    walk(sw, c["id"], "ASSIGNED", "IN_PROGRESS")
    response = move(sw, c["id"], "RESOLVED")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "remark_required"
    edit(sw, f"/api/v1/complaints/{c['id']}", {"remark": "   "})  # blank is not a remark
    assert move(sw, c["id"], "RESOLVED").status_code == 409


def test_closed_complaint_cannot_be_edited_or_commented(people):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    walk(sw, c["id"], "ASSIGNED", "IN_PROGRESS")
    edit(sw, f"/api/v1/complaints/{c['id']}", {"remark": "Fixed"})
    walk(sw, c["id"], "RESOLVED", "CLOSED")
    assert edit(sw, f"/api/v1/complaints/{c['id']}", {"priority": "high"}).status_code == 409
    response = people["emp"].post(f"/api/v1/complaints/{c['id']}/comments", json={"text": "Hi"})
    assert response.status_code == 409


# ---------- assignment, team, issue type ----------


def test_assigning_someone_moves_new_to_assigned(people):
    c = raise_complaint(people["emp"])
    boss_id = my_id(people["super"])
    response = edit(people["sw"], f"/api/v1/complaints/{c['id']}", {"action_by_id": boss_id})
    assert response.status_code == 200
    assert response.json()["status"] == "ASSIGNED"
    assert response.json()["action_by"]["full_name"] == "Boss"


def test_only_team_members_can_be_assigned(people):
    c = raise_complaint(people["emp"])  # software
    sw = people["sw"]
    for person in ("hw", "emp"):
        response = edit(
            sw, f"/api/v1/complaints/{c['id']}", {"action_by_id": my_id(people[person])}
        )
        assert response.status_code == 422
        assert response.json()["error"]["details"][0]["field"] == "action_by_id"
    names = [u["full_name"] for u in sw.get(f"/api/v1/complaints/{c['id']}/assignees").json()]
    assert names == ["Boss", "Sw"]


def test_inactive_admin_cannot_be_assigned(people, make_user):
    gone = make_user("gone", Role.SOFTWARE_ADMIN, active=False)
    c = raise_complaint(people["emp"])
    response = edit(people["sw"], f"/api/v1/complaints/{c['id']}", {"action_by_id": gone.id})
    assert response.status_code == 422


def test_moving_to_another_team_clears_the_handler(people):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    walk(sw, c["id"], "ASSIGNED")
    moved = edit(sw, f"/api/v1/complaints/{c['id']}", {"team": "hardware"}).json()
    assert moved["team"] == "hardware"
    assert moved["action_by"] is None and moved["status"] == "NEW"
    assert moved["can_manage"] is False and moved["next_statuses"] == []
    # It has left the software queue and arrived in the hardware queue.
    assert sw.get(f"/api/v1/complaints/{c['id']}").status_code == 404
    assert people["hw"].get(f"/api/v1/complaints/{c['id']}").json()["can_manage"] is True


def test_changing_issue_type_changes_team(people):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    hardware = type_id(sw, "Hardware")
    changed = edit(sw, f"/api/v1/complaints/{c['id']}", {"issue_type_id": hardware}).json()
    assert changed["issue_type"]["name"] == "Hardware" and changed["team"] == "hardware"


def test_other_type_keeps_the_team(people):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    other = type_id(sw, "Other")
    changed = edit(sw, f"/api/v1/complaints/{c['id']}", {"issue_type_id": other}).json()
    assert changed["issue_type"]["name"] == "Other" and changed["team"] == "software"


def test_bad_issue_type_is_refused(people):
    c = raise_complaint(people["emp"])
    response = edit(people["sw"], f"/api/v1/complaints/{c['id']}", {"issue_type_id": 9999})
    assert response.status_code == 422


def test_shared_complaint_can_be_handled_by_either_team(people):
    c = raise_complaint(people["emp"], "Other", "Something is odd")  # uncertain
    assert c["team"] == "uncertain"
    hw = people["hw"]
    names = [u["full_name"] for u in hw.get(f"/api/v1/complaints/{c['id']}/assignees").json()]
    assert names == ["Boss", "Hw", "Sw"]
    assert walk(hw, c["id"], "ASSIGNED")["action_by"]["full_name"] == "Hw"


def test_remark_can_be_cleared(people):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    assert edit(sw, f"/api/v1/complaints/{c['id']}", {"remark": " Done "}).json()["remark"] == "Done"
    assert edit(sw, f"/api/v1/complaints/{c['id']}", {"remark": ""}).json()["remark"] is None


# ---------- comments and internal notes ----------


def test_employee_never_sees_internal_notes(people):
    c = raise_complaint(people["emp"])
    url = f"/api/v1/complaints/{c['id']}/comments"
    sw, emp = people["sw"], people["emp"]
    assert sw.post(url, json={"text": "Please restart and tell us"}).status_code == 201
    assert sw.post(url, json={"text": "Probably the licence", "internal": True}).status_code == 201
    assert emp.post(url, json={"text": "Restarted, still broken"}).status_code == 201
    assert [m["text"] for m in emp.get(url).json()] == [
        "Please restart and tell us", "Restarted, still broken"
    ]
    staff = sw.get(url).json()
    assert len(staff) == 3 and staff[1]["internal"] is True
    assert staff[2]["author"]["full_name"] == "Emp"


def test_employee_cannot_write_internal_notes(people):
    c = raise_complaint(people["emp"])
    response = people["emp"].post(
        f"/api/v1/complaints/{c['id']}/comments", json={"text": "x", "internal": True}
    )
    assert response.status_code == 403


@pytest.mark.parametrize("text", ["", "   ", "x" * 2001])
def test_bad_comments_are_rejected(people, text):
    c = raise_complaint(people["emp"])
    assert people["emp"].post(
        f"/api/v1/complaints/{c['id']}/comments", json={"text": text}
    ).status_code == 422


def test_strangers_cannot_read_or_write_comments(people, signed_in):
    c = raise_complaint(people["emp"])
    other = signed_in("other")
    url = f"/api/v1/complaints/{c['id']}/comments"
    assert other.get(url).status_code == 404
    assert other.post(url, json={"text": "hi"}).status_code == 404
    assert other.get(f"/api/v1/complaints/{c['id']}/history").status_code == 404


# ---------- history and audit ----------


def test_history_records_every_change(people, db):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    walk(sw, c["id"], "ASSIGNED")
    edit(sw, f"/api/v1/complaints/{c['id']}", {"priority": "high", "remark": "Checking"})
    move(sw, c["id"], "IN_PROGRESS", note="Looking at it now")
    entries = people["emp"].get(f"/api/v1/complaints/{c['id']}/history").json()
    assert [(e["field"], e["old_value"], e["new_value"]) for e in entries] == [
        ("status", None, "NEW"),
        ("action_by", None, "Sw"),
        ("status", "NEW", "ASSIGNED"),
        ("priority", "medium", "high"),
        ("remark", None, "Checking"),
        ("status", "ASSIGNED", "IN_PROGRESS"),
    ]
    assert entries[0]["actor"]["full_name"] == "Emp"
    assert entries[-1]["note"] == "Looking at it now"
    actions = db.scalars(select(AuditLog.action).order_by(AuditLog.id)).all()
    assert actions.count("complaint.status") == 2 and "complaint.update" in actions


def test_saving_nothing_new_records_nothing(people, db):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    edit(sw, f"/api/v1/complaints/{c['id']}", {"priority": "medium"})
    assert len(sw.get(f"/api/v1/complaints/{c['id']}/history").json()) == 1
    assert "complaint.update" not in db.scalars(select(AuditLog.action)).all()


# ---------- queue filters ----------


def ids(client, **params) -> list[int]:
    response = client.get("/api/v1/complaints", params=params)
    assert response.status_code == 200, response.text
    return [c["id"] for c in response.json()["items"]]


def test_filters(people, db):
    emp, boss = people["emp"], people["super"]
    omega = raise_complaint(emp, "Omega", "Omega licence expired")
    printer = raise_complaint(emp, "Hardware", "Printer jammed 100% of the time")
    other = raise_complaint(emp, "Other", "Strange noise")
    walk(boss, printer["id"], "ASSIGNED")  # boss is now "Action by"

    assert ids(boss, status="ASSIGNED") == [printer["id"]]
    assert ids(boss, team="software") == [omega["id"]]
    assert ids(boss, issue_type_id=type_id(boss, "Other")) == [other["id"]]
    assert ids(boss, q="LICENCE") == [omega["id"]]
    assert ids(boss, q=f"#{other['id']}") == [other["id"]]
    assert ids(boss, q="100%") == [printer["id"]]  # % is a letter, not a wildcard
    assert ids(boss, q="_") == []
    assert set(ids(boss, q="emp")) == {omega["id"], printer["id"], other["id"]}  # user name
    assert ids(boss, mine="true") == [printer["id"]]
    assert ids(boss, team="hardware", status="NEW") == []


def test_date_filter_uses_whole_office_days(people, db):
    emp, boss = people["emp"], people["super"]
    old = raise_complaint(emp, "Omega", "Old one")
    new = raise_complaint(emp, "Omega", "New one")
    # 1 March 2026, 23:30 in India is still 1 March there, but 18:00 UTC.
    when = datetime(2026, 3, 1, 18, 0, tzinfo=UTC)
    db.execute(update(Complaint).where(Complaint.id == old["id"]).values(reported_on=when))
    db.commit()
    assert ids(boss, start_date="2026-03-01", end_date="2026-03-01") == [old["id"]]
    assert ids(boss, start_date="2026-03-02", end_date="2026-03-31") == []
    assert ids(boss, end_date="2026-02-28") == []
    today = (datetime.now(UTC) + timedelta(hours=5, minutes=30)).date().isoformat()
    assert ids(boss, start_date=today) == [new["id"]]


def test_start_after_end_is_refused(people):
    response = people["super"].get(
        "/api/v1/complaints", params={"start_date": "2026-03-02", "end_date": "2026-03-01"}
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    "params", [{"status": "DONE"}, {"team": "x"}, {"start_date": "1-2-3"}, {"q": "x" * 201}]
)
def test_bad_filters_are_refused(people, params):
    assert people["super"].get("/api/v1/complaints", params=params).status_code == 422


def test_filters_never_widen_what_you_see(people, signed_in):
    raise_complaint(people["emp"], "Omega", "Mine")
    stranger = signed_in("stranger")
    assert ids(stranger, q="Mine") == []
    assert ids(people["hw"], team="software") == []
