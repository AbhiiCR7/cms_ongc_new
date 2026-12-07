"""Day 6: notifications (saved list, read/unread, live WebSocket) and the
employee's "Is it fixed?" answer."""

import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from starlette.websockets import WebSocketDisconnect

from app.models import Notification, OutboxEvent, Role
from tests.test_complaints import raise_complaint
from tests.test_workflow import edit, move, my_id, version_of


@pytest.fixture
def people(signed_in):
    return {
        "emp": signed_in("emp"),
        "hw": signed_in("hw", Role.HARDWARE_ADMIN),
        "hw2": signed_in("hw2", Role.HARDWARE_ADMIN),
        "sw": signed_in("sw", Role.SOFTWARE_ADMIN),
        "boss": signed_in("boss", Role.SUPER_ADMIN),
        "appr": signed_in("appr", Role.APPROVER),
    }


def inbox(client, **params) -> dict:
    response = client.get("/api/v1/notifications", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def messages(client) -> list[str]:
    return [n["message"] for n in inbox(client)["items"]]


def resolve(people, c):
    """Software complaint: sw takes it, starts, writes the remark and resolves."""
    sw = people["sw"]
    url = f"/api/v1/complaints/{c['id']}"
    assert move(sw, c["id"], "ASSIGNED").status_code == 200
    assert move(sw, c["id"], "IN_PROGRESS").status_code == 200
    assert edit(sw, url, {"remark": "Reinstalled the licence"}).status_code == 200
    assert move(sw, c["id"], "RESOLVED").status_code == 200


# ---------- who is told ----------


def test_new_complaint_tells_its_team_only(people):
    raise_complaint(people["emp"])  # Omega: software team
    assert len(inbox(people["sw"])["items"]) == 1
    assert "New Omega complaint #1" in inbox(people["sw"])["items"][0]["message"]
    for other in ("hw", "hw2", "appr", "emp", "boss"):  # not the author, not another team
        assert inbox(people[other])["items"] == [], other


def test_hardware_complaint_tells_every_hardware_admin(people):
    raise_complaint(people["emp"], "Hardware", "Mouse broken")
    assert len(inbox(people["hw"])["items"]) == 1 and len(inbox(people["hw2"])["items"]) == 1
    assert inbox(people["sw"])["items"] == []


def test_assigning_tells_the_assignee_not_the_actor(people):
    c = raise_complaint(people["emp"], "Hardware", "Mouse broken")
    hw2_id = my_id(people["hw2"])
    assert edit(people["hw"], f"/api/v1/complaints/{c['id']}", {"action_by_id": hw2_id}).status_code == 200
    assert "assigned to you" in messages(people["hw2"])[0]
    assert all("assigned to you" not in m for m in messages(people["hw"]))


def test_resolving_tells_the_employee_and_closing_by_them_tells_staff(people):
    c = raise_complaint(people["emp"])
    resolve(people, c)
    note = inbox(people["emp"])["items"][0]
    assert note["type"] == "complaint.resolved" and note["complaint_id"] == c["id"]
    assert "resolved" in note["message"]
    # In progress / assigned also reached the employee, newest first.
    assert len(inbox(people["emp"])["items"]) >= 3


def test_comments_go_to_the_right_people_and_internal_notes_never_to_the_employee(people):
    c = raise_complaint(people["emp"])
    url = f"/api/v1/complaints/{c['id']}"
    assert move(people["sw"], c["id"], "ASSIGNED").status_code == 200
    before = len(inbox(people["emp"])["items"])
    # Internal note by the boss: only the person working on it hears of it.
    assert people["boss"].post(f"{url}/comments", json={"text": "careful", "internal": True}).status_code == 201
    assert len(inbox(people["emp"])["items"]) == before
    assert any("Internal note" in m for m in messages(people["sw"]))
    # Public message by staff: the employee hears of it.
    assert people["sw"].post(f"{url}/comments", json={"text": "Please send a photo"}).status_code == 201
    assert "New message from the support team" in messages(people["emp"])[0]
    # Reply by the employee: the person working on it hears of it.
    assert people["emp"].post(f"{url}/comments", json={"text": "Here it is"}).status_code == 201
    assert any("wrote on complaint" in m for m in messages(people["sw"]))


def test_employee_comment_before_assignment_reaches_the_whole_team(people):
    c = raise_complaint(people["emp"], "Hardware", "Mouse broken")
    people["emp"].post(f"/api/v1/complaints/{c['id']}/comments", json={"text": "urgent"})
    assert any("wrote on complaint" in m for m in messages(people["hw"]))
    assert any("wrote on complaint" in m for m in messages(people["hw2"]))


# ---------- the list, read and unread ----------


def test_unread_count_read_one_and_read_all(people):
    for _ in range(3):
        raise_complaint(people["emp"])
    sw = people["sw"]
    assert inbox(sw)["unread"] == 3
    first = inbox(sw)["items"][0]["id"]
    assert sw.post(f"/api/v1/notifications/{first}/read").status_code == 204
    assert inbox(sw)["unread"] == 2
    assert [n["id"] for n in inbox(sw, unread_only="true")["items"]] == [
        n["id"] for n in inbox(sw)["items"] if n["read_at"] is None
    ]
    assert sw.post("/api/v1/notifications/read-all").status_code == 204
    assert inbox(sw)["unread"] == 0 and len(inbox(sw)["items"]) == 3  # kept, just read


def test_nobody_reads_someone_elses_notification(people):
    raise_complaint(people["emp"])
    note_id = inbox(people["sw"])["items"][0]["id"]
    for who in ("hw", "emp", "boss"):
        response = people[who].post(f"/api/v1/notifications/{note_id}/read")
        assert response.status_code == 404, who
    assert inbox(people["sw"])["unread"] == 1  # still unread
    assert people["sw"].post("/api/v1/notifications/99999/read").status_code == 404
    assert people["sw"].post("/api/v1/notifications/0/read").status_code == 404


def test_notifications_need_sign_in_and_the_header(people, new_client):
    anon = new_client()
    assert anon.get("/api/v1/notifications").status_code == 401
    assert anon.post("/api/v1/notifications/read-all").status_code == 401
    no_header = TestClient(people["sw"].app, cookies=people["sw"].cookies)
    assert no_header.post("/api/v1/notifications/read-all").status_code == 403


def test_a_failed_change_leaves_no_notification(people, db):
    c = raise_complaint(people["emp"])
    before = db.scalar(select(func.count()).select_from(Notification))
    # Resolving without a remark is refused, so nobody may be told about it.
    people["sw"].post(f"/api/v1/complaints/{c['id']}/status",
                      json={"status": "ASSIGNED", "version": version_of(people["sw"], f"/api/v1/complaints/{c['id']}")})
    assert move(people["sw"], c["id"], "IN_PROGRESS").status_code == 200
    mid = db.scalar(select(func.count()).select_from(Notification))
    assert move(people["sw"], c["id"], "RESOLVED").status_code == 409
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Notification)) == mid > before


def test_every_notification_has_a_live_event(people, db):
    raise_complaint(people["emp"], "Hardware", "Mouse")
    assert db.scalar(select(func.count()).select_from(Notification)) == 2
    assert db.scalar(select(func.count()).select_from(OutboxEvent)) == 2


# ---------- "Is it fixed?" ----------


def test_employee_confirms_fixed_and_it_closes(people):
    c = raise_complaint(people["emp"])
    resolve(people, c)
    seen = people["emp"].get(f"/api/v1/complaints/{c['id']}").json()
    assert seen["can_confirm"] is True
    response = people["emp"].post(
        f"/api/v1/complaints/{c['id']}/feedback", json={"version": seen["version"], "solved": True}
    )
    assert response.status_code == 200 and response.json()["status"] == "CLOSED"
    assert response.json()["can_confirm"] is False
    assert any("confirmed" in m for m in messages(people["sw"]))
    history = people["emp"].get(f"/api/v1/complaints/{c['id']}/history").json()
    assert history[-1]["new_value"] == "CLOSED" and "fixed" in history[-1]["note"]


def test_employee_reopens_with_a_reason(people):
    c = raise_complaint(people["emp"])
    resolve(people, c)
    version = people["emp"].get(f"/api/v1/complaints/{c['id']}").json()["version"]
    response = people["emp"].post(
        f"/api/v1/complaints/{c['id']}/feedback",
        json={"version": version, "solved": False, "reason": "Still shows the licence error"},
    )
    body = response.json()
    assert response.status_code == 200 and body["status"] == "REOPENED"
    assert body["resolved_on"] is None
    comments = people["emp"].get(f"/api/v1/complaints/{c['id']}/comments").json()
    assert comments[-1]["text"] == "Not fixed: Still shows the licence error"
    assert any("reopened" in m and "licence error" in m for m in messages(people["sw"]))
    # The team can take it up again.
    assert body["can_confirm"] is False
    assert move(people["sw"], c["id"], "IN_PROGRESS").status_code == 200


def test_reopening_needs_a_reason(people):
    c = raise_complaint(people["emp"])
    resolve(people, c)
    version = people["emp"].get(f"/api/v1/complaints/{c['id']}").json()["version"]
    for reason in (None, "", "no", "     "):
        body = {"version": version, "solved": False} | ({} if reason is None else {"reason": reason})
        assert people["emp"].post(f"/api/v1/complaints/{c['id']}/feedback", json=body).status_code == 422
    assert people["emp"].get(f"/api/v1/complaints/{c['id']}").json()["status"] == "RESOLVED"


def test_only_the_owner_answers_and_only_when_resolved(people, signed_in):
    c = raise_complaint(people["emp"])
    url = f"/api/v1/complaints/{c['id']}/feedback"
    # Not resolved yet.
    assert people["emp"].post(url, json={"version": 1, "solved": True}).json()["error"]["code"] == "not_resolved"
    resolve(people, c)
    version = people["emp"].get(f"/api/v1/complaints/{c['id']}").json()["version"]
    body = {"version": version, "solved": True}
    assert people["sw"].post(url, json=body).status_code == 403  # staff cannot answer for them
    assert people["boss"].post(url, json=body).status_code == 403
    assert people["hw"].post(url, json=body).status_code == 404  # cannot even see it
    assert signed_in("other").post(url, json=body).status_code == 404
    assert people["emp"].get(f"/api/v1/complaints/{c['id']}").json()["status"] == "RESOLVED"


def test_feedback_with_an_old_version_is_refused(people):
    c = raise_complaint(people["emp"])
    resolve(people, c)
    response = people["emp"].post(
        f"/api/v1/complaints/{c['id']}/feedback", json={"version": 1, "solved": True}
    )
    assert response.status_code == 409 and response.json()["error"]["code"] == "stale_version"


def test_answering_twice_is_refused(people):
    c = raise_complaint(people["emp"])
    resolve(people, c)
    version = people["emp"].get(f"/api/v1/complaints/{c['id']}").json()["version"]
    url = f"/api/v1/complaints/{c['id']}/feedback"
    assert people["emp"].post(url, json={"version": version, "solved": True}).status_code == 200
    again = people["emp"].post(url, json={"version": version + 1, "solved": True})
    assert again.status_code == 409


# ---------- live WebSocket ----------


def connect(client, **headers):
    base = {"origin": "http://testserver", "host": "testserver"} | headers
    return client.websocket_connect("/api/v1/ws", headers=base)


def sign(app, name):
    client = TestClient(app, headers={"X-Requested-With": "smartdesk"})
    response = client.post("/api/v1/auth/login", json={"username": name, "password": "Test-password-123"})
    assert response.status_code == 200
    return client


def test_live_event_reaches_a_connected_browser(people, app):
    """End to end: a complaint is raised and the team admin's open socket gets it."""
    with TestClient(app):  # starting the app starts the live loop
        sw, emp = sign(app, "sw"), sign(app, "emp")
        with connect(sw) as socket:
            raise_complaint(emp)
            event = socket.receive_json()
        assert event["type"] == "complaint.created" and event["complaint_id"] == 1
        assert event["notification_id"] == inbox(sw)["items"][0]["id"]
        assert "New Omega complaint #1" in event["message"]


class FakeSocket:
    def __init__(self):
        self.got = []

    async def send_json(self, payload):
        self.got.append(payload)


def test_hub_sends_each_event_once_and_only_to_its_owner(people, app, db):
    import asyncio

    from app.notifications.live import Hub

    hub = Hub()
    hw_id, sw_id = my_id(people["hw"]), my_id(people["sw"])
    mine, theirs = FakeSocket(), FakeSocket()
    hub.add(sw_id, mine)
    hub.add(hw_id, theirs)

    async def round_():
        return await hub.deliver(app.state.engine)

    asyncio.run(round_())  # first look: remembers "now"; nothing older is sent
    raise_complaint(people["emp"])  # Omega -> software team -> sw only
    assert asyncio.run(round_()) == 1
    assert len(mine.got) == 1 and theirs.got == []
    assert asyncio.run(round_()) == 0  # same event is not sent again
    assert len(mine.got) == 1


def test_events_from_before_the_server_started_are_not_replayed(people, app):
    import asyncio

    from app.notifications.live import Hub

    raise_complaint(people["emp"])  # happened before this Hub exists
    hub = Hub()
    socket = FakeSocket()
    hub.add(my_id(people["sw"]), socket)
    asyncio.run(hub.deliver(app.state.engine))
    assert socket.got == []  # the bell list (GET /notifications) is how old ones are read


def test_a_broken_socket_does_not_stop_others(people, app):
    import asyncio

    from app.notifications.live import Hub

    class Broken:
        async def send_json(self, payload):
            raise RuntimeError("gone")

    hub = Hub()
    asyncio.run(hub.deliver(app.state.engine))
    sw_id = my_id(people["sw"])
    good = FakeSocket()
    hub.add(sw_id, Broken())
    hub.add(sw_id, good)
    raise_complaint(people["emp"])
    asyncio.run(hub.deliver(app.state.engine))
    assert len(good.got) == 1 and len(hub.sockets[sw_id]) == 1


def test_signing_out_closes_the_live_connection(people, app, monkeypatch):
    from app.notifications import router as live_router

    monkeypatch.setattr(live_router, "RECHECK_SECONDS", 0.3)
    with TestClient(app):
        sw = sign(app, "sw")
        with connect(sw) as socket:
            assert sw.post("/api/v1/auth/logout").status_code in (200, 204)
            with pytest.raises(WebSocketDisconnect) as closed:
                socket.receive_json()  # waits until the server notices (about 0.3 s)
            assert closed.value.code == 4401


def test_websocket_refused_without_sign_in_or_from_another_site(people, app):
    anon = TestClient(app)
    with pytest.raises(WebSocketDisconnect) as refused:
        with connect(anon):
            pass
    assert refused.value.code == 4401
    # Signed in, but the page comes from another website.
    with pytest.raises(WebSocketDisconnect) as foreign:
        with connect(people["sw"], origin="https://evil.example"):
            pass
    assert foreign.value.code == 4403
    with pytest.raises(WebSocketDisconnect) as missing:
        with people["sw"].websocket_connect("/api/v1/ws", headers={"host": "testserver"}):
            pass
    assert missing.value.code == 4403
