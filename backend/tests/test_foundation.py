"""Day 5 foundation: versions, new statuses, permissions table, teams, last super admin."""

import pytest
from sqlalchemy import delete, select, update

from app.models import Complaint, Role, RolePermission, SupportTeam, TeamMember, User
from tests.test_complaints import raise_complaint
from tests.test_workflow import edit, move, my_id, version_of, walk


@pytest.fixture
def people(signed_in):
    return {
        "emp": signed_in("emp"),
        "sw": signed_in("sw", Role.SOFTWARE_ADMIN),
        "hw": signed_in("hw", Role.HARDWARE_ADMIN),
        "boss": signed_in("boss", Role.SUPER_ADMIN),
    }


def url(c) -> str:
    return f"/api/v1/complaints/{c['id']}"


# ---------- optimistic versions ----------


def test_version_goes_up_with_every_save(people):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    first = version_of(sw, url(c))
    edit(sw, url(c), {"priority": "high"})
    assert version_of(sw, url(c)) > first


def test_stale_edit_is_refused_and_nothing_is_lost(people):
    c = raise_complaint(people["emp"])
    sw, boss = people["sw"], people["boss"]
    opened = version_of(sw, url(c))  # both open the same complaint
    assert boss.patch(url(c), json={"version": opened, "remark": "Boss was first"}).status_code == 200

    late = sw.patch(url(c), json={"version": opened, "priority": "high", "remark": "Sw overwrites"})
    assert late.status_code == 409
    assert late.json()["error"]["code"] == "stale_version"
    seen = sw.get(url(c)).json()
    assert seen["remark"] == "Boss was first" and seen["priority"] == "medium"


def test_stale_status_move_is_refused(people):
    c = raise_complaint(people["emp"])
    sw, boss = people["sw"], people["boss"]
    opened = version_of(sw, url(c))
    assert move(boss, c["id"], "ASSIGNED").status_code == 200
    response = sw.post(f"{url(c)}/status", json={"status": "ASSIGNED", "version": opened})
    assert response.status_code == 409 and response.json()["error"]["code"] == "stale_version"


def test_version_is_required(people):
    c = raise_complaint(people["emp"])
    assert people["sw"].patch(url(c), json={"priority": "high"}).status_code == 422
    assert people["sw"].post(f"{url(c)}/status", json={"status": "ASSIGNED"}).status_code == 422


# ---------- statuses ----------


def test_escalate_and_come_back(people):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    out = walk(sw, c["id"], "ASSIGNED", "ESCALATED")
    assert out["status"] == "ESCALATED"
    assert out["next_statuses"] == ["ASSIGNED", "IN_PROGRESS"]
    assert walk(sw, c["id"], "IN_PROGRESS")["status"] == "IN_PROGRESS"


@pytest.mark.parametrize("target", ["WAITING_FOR_APPROVAL"])
def test_approval_states_cannot_be_set_by_hand(people, target):
    c = raise_complaint(people["emp"])
    sw = people["sw"]
    walk(sw, c["id"], "ASSIGNED", "IN_PROGRESS")
    response = move(sw, c["id"], target)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_status_move"
    assert target not in sw.get(url(c)).json()["next_statuses"]


def test_waiting_for_approval_cannot_leave_by_hand(people, db):
    c = raise_complaint(people["emp"])
    db.execute(update(Complaint).where(Complaint.id == c["id"]).values(status="WAITING_FOR_APPROVAL"))
    db.commit()
    seen = people["sw"].get(url(c)).json()
    assert seen["next_statuses"] == ["ESCALATED"]
    assert move(people["sw"], c["id"], "RESOLVED").status_code == 409
    assert move(people["sw"], c["id"], "IN_PROGRESS").status_code == 409


# ---------- permissions table ----------


def test_permission_rows_decide_not_the_code(people, db):
    assert people["sw"].get("/api/v1/users").status_code == 403
    db.add(RolePermission(role="software_admin", permission_code="users.manage"))
    db.commit()
    try:
        assert people["sw"].get("/api/v1/users").status_code == 200
    finally:
        db.execute(
            delete(RolePermission).where(
                RolePermission.role == "software_admin",
                RolePermission.permission_code == "users.manage",
            )
        )
        db.commit()
    assert people["sw"].get("/api/v1/users").status_code == 403


def test_seeded_grants(db):
    grants = {
        (g.role, g.permission_code) for g in db.scalars(select(RolePermission)).all()
    }
    assert ("super_admin", "users.manage") in grants
    assert ("approver", "solutions.approve") in grants
    assert ("employee", "users.manage") not in grants
    # The super admin does not automatically approve solutions (separation of duties).
    assert ("super_admin", "solutions.approve") not in grants
    assert not [g for g in grants if g[0] == "employee"]


# ---------- teams ----------


def team_id(db, key: str) -> int:
    return db.scalar(select(SupportTeam.id).where(SupportTeam.key == key))


def test_super_admin_manages_team_members(people, db):
    boss, sw = people["boss"], people["sw"]
    teams = boss.get("/api/v1/teams").json()
    assert [t["key"] for t in teams] == ["hardware", "software"]
    sw_id = team_id(db, "software")
    added = boss.post(f"/api/v1/teams/{sw_id}/members", json={"user_id": my_id(sw)})
    assert added.status_code == 201
    assert [m["full_name"] for m in added.json()["members"]] == ["Sw"]
    again = boss.post(f"/api/v1/teams/{sw_id}/members", json={"user_id": my_id(sw)})
    assert again.status_code == 409 and again.json()["error"]["code"] == "already_member"
    assert boss.delete(f"/api/v1/teams/{sw_id}/members/{my_id(sw)}").status_code == 204
    assert db.scalar(select(TeamMember.user_id)) is None


def test_only_the_right_people_can_join_a_team(people, db):
    boss = people["boss"]
    sw_id = team_id(db, "software")
    for who in ("hw", "emp"):
        response = boss.post(f"/api/v1/teams/{sw_id}/members", json={"user_id": my_id(people[who])})
        assert response.status_code == 422
    assert boss.post(f"/api/v1/teams/{sw_id}/members", json={"user_id": 99999}).status_code == 422
    assert boss.post("/api/v1/teams/999/members", json={"user_id": 1}).status_code == 404


def test_others_cannot_touch_teams(people, db):
    sw_id = team_id(db, "software")
    for who in ("emp", "sw", "hw"):
        client = people[who]
        assert client.get("/api/v1/teams").status_code == 403
        assert client.post(f"/api/v1/teams/{sw_id}/members", json={"user_id": 1}).status_code == 403


# ---------- last super admin ----------


def test_cannot_remove_the_last_active_super_admin(people, db):
    from app.errors import ApiError
    from app.users.router import keep_one_super_admin

    boss = db.scalar(select(User).where(User.username == "boss"))
    with pytest.raises(ApiError) as caught:
        keep_one_super_admin(db, boss)
    assert caught.value.code == "last_super_admin"
    db.rollback()


def test_a_second_super_admin_can_be_removed_by_the_first(people, make_user, db):
    other = make_user("boss2", Role.SUPER_ADMIN)
    response = people["boss"].patch(f"/api/v1/users/{other.id}", json={"active": False})
    assert response.status_code == 200
    # Now boss is the last one: removing them is refused (here by the self rule,
    # and by keep_one_super_admin if the first check were ever bypassed).
    me = my_id(people["boss"])
    assert people["boss"].patch(f"/api/v1/users/{me}", json={"active": False}).status_code == 409


def test_issue_type_spelling(people):
    names = [t["name"] for t in people["emp"].get("/api/v1/issue-types").json()]
    assert "Geotomo" in names and "Geotoma" not in names
