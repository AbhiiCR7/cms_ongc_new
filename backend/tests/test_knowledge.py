"""Day 7: solutions and knowledge. Versions, independent approval, step-up password,
retire and restore, documents, search, and the Contact Us list."""

import functools
import io
import zipfile

import pytest
from docx import Document
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.models import AuditLog, Role, RolePermission, SolutionVersion
from tests.conftest import PASSWORD
from tests.test_complaints import raise_complaint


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


# ---------- helpers ----------


def new_solution(title="Fix printer jam", team="hardware", body="Open tray 2 and remove the sheet", **extra):
    return {"title": title, "team": team, "body": body, **extra}


def write(client, team="hardware", title="Fix printer jam", body="Open tray 2 and remove the sheet", **extra):
    response = client.post("/api/v1/solutions", json=new_solution(title, team, body, **extra))
    assert response.status_code == 201, response.text
    return response.json()


def latest(solution) -> int:
    return solution["versions"][-1]["id"]


def submit(client, version_id):
    response = client.post(f"/api/v1/versions/{version_id}/submit")
    assert response.status_code == 200, response.text
    return response.json()


def approve(client, version_id, password=PASSWORD):
    return client.post(f"/api/v1/versions/{version_id}/approve", json={"password": password})


def published(people, team="hardware", author="hw", **kw):
    """A solution that is written, submitted and approved."""
    solution = write(people[author], team, **kw)
    submit(people[author], latest(solution))
    done = approve(people["appr"], latest(solution))
    assert done.status_code == 200, done.text
    return done.json()


def get(client, solution_id):
    return client.get(f"/api/v1/solutions/{solution_id}")


def hits(client, q):
    response = client.get("/api/v1/search", params={"q": q})
    assert response.status_code == 200, response.text
    return response.json()


def retire(client, solution_id, password=PASSWORD, reason="Printers replaced"):
    return client.post(
        f"/api/v1/solutions/{solution_id}/retire", json={"password": password, "reason": reason}
    )


@functools.cache  # the same bytes every time (a zip stores the time it was written)
def docx_bytes() -> bytes:
    document = Document()
    document.add_paragraph("Steps")
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def pptx_bytes() -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("ppt/presentation.xml", "<p/>")
    return out.getvalue()


PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF"


def upload(client, version_id, name, content):
    return client.post(
        f"/api/v1/versions/{version_id}/files",
        files={"file": (name, content, "application/octet-stream")},
    )


# ---------- who may use it ----------


def test_employees_have_no_access(people):
    s = write(people["hw"])
    emp = people["emp"]
    assert emp.get("/api/v1/solutions").status_code == 403
    assert emp.post("/api/v1/solutions", json=new_solution()).status_code == 403
    assert emp.get(f"/api/v1/solutions/{s['id']}").status_code == 403
    assert emp.get("/api/v1/search", params={"q": "printer"}).status_code == 403
    assert emp.get("/api/v1/approvals").status_code == 403
    assert emp.get("/api/v1/solution-files/1").status_code == 403


def test_anonymous_and_missing_header(people, new_client):
    anon = new_client()
    assert anon.get("/api/v1/solutions").status_code == 401
    assert anon.get("/api/v1/search", params={"q": "x"}).status_code == 401
    bare = type(people["hw"])(people["hw"].app, cookies=people["hw"].cookies)
    assert bare.post("/api/v1/solutions", json=new_solution()).status_code == 403


def test_writers_work_only_in_their_own_team(people):
    assert people["hw"].post("/api/v1/solutions", json=new_solution(team="software")).status_code == 403
    assert people["sw"].post("/api/v1/solutions", json=new_solution(team="hardware")).status_code == 403
    assert write(people["boss"], "software")["team"] == "software"
    assert write(people["boss"], "hardware")["team"] == "hardware"
    # An approver reviews; they do not write.
    assert people["appr"].post("/api/v1/solutions", json=new_solution()).status_code == 403


def test_teams_cannot_see_each_others_solutions(people):
    s = published(people, "software", author="sw", title="Outlook licence")
    assert get(people["hw"], s["id"]).status_code == 404
    assert get(people["sw"], s["id"]).status_code == 200
    assert get(people["boss"], s["id"]).status_code == 200
    assert get(people["appr"], s["id"]).status_code == 200
    assert hits(people["hw"], "outlook") == []
    assert len(hits(people["sw"], "outlook")) == 1
    assert len(hits(people["boss"], "outlook")) == 1
    assert people["hw"].get("/api/v1/solutions").json()["total"] == 0


def test_bad_ids_are_not_found(people):
    for bad in (0, 2**31, 99999):
        assert people["hw"].get(f"/api/v1/solutions/{bad}").status_code == 404
        assert people["hw"].post(f"/api/v1/versions/{bad}/submit").status_code == 404
        assert people["hw"].get(f"/api/v1/solution-files/{bad}").status_code == 404


# ---------- writing and versions ----------


def test_a_new_solution_is_a_private_draft(people):
    s = write(people["hw"], title="  Fix printer jam  ")
    assert s["title"] == "Fix printer jam" and s["status"] == "active"
    v = s["versions"][0]
    assert (v["number"], v["status"], v["author"]["full_name"]) == (1, "draft", "Hw")
    assert v["can_edit"] and v["can_submit"] and not v["can_review"]
    assert s["current_version_id"] is None and s["can_new_version"] is False
    # Others of the same team and the approver: not even a trace of it.
    for who in ("hw2", "appr"):
        assert get(people[who], s["id"]).status_code == 404
        assert people[who].get("/api/v1/solutions").json()["total"] == 0
    assert get(people["boss"], s["id"]).status_code == 200  # the super admin may look


def test_title_and_text_are_required_and_limited(people):
    for body in (
        new_solution(title=""),
        new_solution(title="   "),
        new_solution(body="  "),
        new_solution(title="x" * 201),
        new_solution(body="x" * 20001),
        new_solution(team="uncertain"),
        new_solution(status="approved"),
    ):
        assert people["hw"].post("/api/v1/solutions", json=body).status_code == 422, body


def test_only_the_author_edits_a_draft(people):
    s = write(people["hw"])
    v = latest(s)
    ok = people["hw"].patch(f"/api/v1/versions/{v}", json={"title": "New title", "body": "New words"})
    assert ok.status_code == 200 and ok.json()["versions"][0]["title"] == "New title"
    assert people["boss"].patch(f"/api/v1/versions/{v}", json={"title": "Hijack"}).status_code == 403
    assert people["hw2"].patch(f"/api/v1/versions/{v}", json={"title": "Hijack"}).status_code == 404
    assert people["hw"].patch(f"/api/v1/versions/{v}", json={}).status_code == 422
    assert people["hw"].patch(f"/api/v1/versions/{v}", json={"title": None}).status_code == 422


def test_a_submitted_version_is_frozen(people):
    s = write(people["hw"])
    v = latest(s)
    submit(people["hw"], v)
    frozen = people["hw"].patch(f"/api/v1/versions/{v}", json={"body": "sneaky edit"})
    assert frozen.status_code == 409 and frozen.json()["error"]["code"] == "version_frozen"
    assert upload(people["hw"], v, "a.txt", b"hello").status_code == 409
    assert people["hw"].post(f"/api/v1/versions/{v}/submit").status_code == 409  # not a draft any more


def test_author_can_take_a_pending_version_back(people):
    s = write(people["hw"])
    v = latest(s)
    submit(people["hw"], v)
    assert people["boss"].post(f"/api/v1/versions/{v}/withdraw").status_code == 403
    assert people["hw"].post(f"/api/v1/versions/{v}/withdraw").status_code == 200
    again = people["hw"].patch(f"/api/v1/versions/{v}", json={"body": "better words"})
    assert again.status_code == 200
    assert people["hw"].post(f"/api/v1/versions/{v}/withdraw").status_code == 409  # a draft now


def test_only_one_version_is_open_at_a_time(people):
    s = published(people)
    first = people["hw"].post(f"/api/v1/solutions/{s['id']}/versions")
    assert first.status_code == 201 and first.json()["versions"][-1]["number"] == 2
    second = people["hw2"].post(f"/api/v1/solutions/{s['id']}/versions")
    assert second.status_code == 409 and second.json()["error"]["code"] == "version_open"
    assert people["appr"].post(f"/api/v1/solutions/{s['id']}/versions").status_code == 403


def test_database_allows_only_one_open_version(people, db):
    s = write(people["hw"])
    author_id = db.scalar(select(SolutionVersion.author_id))
    db.add(
        SolutionVersion(
            solution_id=s["id"], number=2, title="t", body="b", status="draft", author_id=author_id
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


# ---------- independent approval ----------


def test_an_approver_publishes_after_typing_the_password_again(people):
    s = write(people["hw"], title="Fix printer jam")
    v = latest(s)
    submit(people["hw"], v)
    # The approver is told, and finds it in the approvals list.
    note = people["appr"].get("/api/v1/notifications").json()["items"][0]
    assert note["type"] == "solution.pending" and note["solution_id"] == s["id"]
    queue = people["appr"].get("/api/v1/approvals").json()
    assert [(r["version_id"], r["title"], r["number"]) for r in queue] == [(v, "Fix printer jam", 1)]
    # Wrong password: nothing changes.
    wrong = approve(people["appr"], v, "Not-the-password-1")
    assert wrong.status_code == 403 and wrong.json()["error"]["code"] == "step_up_failed"
    assert get(people["appr"], s["id"]).json()["versions"][0]["status"] == "pending"
    assert hits(people["hw"], "printer") == []
    # Right password.
    done = approve(people["appr"], v)
    assert done.status_code == 200
    version = done.json()["versions"][0]
    assert version["status"] == "approved" and version["reviewed_by"]["full_name"] == "Appr"
    assert done.json()["current_version_id"] == v
    assert len(hits(people["hw"], "printer")) == 1
    # The author is told; the approvals list is empty again.
    assert "approved" in people["hw"].get("/api/v1/notifications").json()["items"][0]["message"]
    assert people["appr"].get("/api/v1/approvals").json() == []


def test_the_author_and_the_super_admin_cannot_approve(people):
    s = write(people["hw"])
    v = latest(s)
    submit(people["hw"], v)
    assert approve(people["hw"], v).status_code == 403  # writers do not approve
    assert approve(people["boss"], v).status_code == 403  # no automatic bypass
    assert approve(people["hw2"], v).status_code == 403
    assert approve(people["emp"], v).status_code == 403
    assert get(people["hw"], s["id"]).json()["versions"][0]["status"] == "pending"


def test_an_approver_cannot_approve_their_own_solution(people, db):
    """Even if someone gives the approver the right to write, the rule still holds."""
    db.add(RolePermission(role="approver", permission_code="solutions.draft"))
    db.commit()
    try:
        own = write(people["appr"], "hardware")  # the approver is now allowed to write
        v = latest(own)
        submit(people["appr"], v)
        approved = approve(people["appr"], v)
        assert approved.status_code == 403 and approved.json()["error"]["code"] == "own_solution"
        rejected = people["appr"].post(f"/api/v1/versions/{v}/reject", json={"reason": "my own text"})
        assert rejected.status_code == 403 and rejected.json()["error"]["code"] == "own_solution"
        # The database refuses it as well, whatever the code does.
        with pytest.raises(IntegrityError):
            db.execute(
                update(SolutionVersion)
                .where(SolutionVersion.id == v)
                .values(status="approved", reviewed_by_id=SolutionVersion.author_id)
            )
            db.commit()
        db.rollback()
    finally:
        db.rollback()
        db.query(RolePermission).filter_by(role="approver", permission_code="solutions.draft").delete()
        db.commit()


def test_rejecting_needs_a_reason_and_sends_it_back(people):
    s = write(people["hw"])
    v = latest(s)
    submit(people["hw"], v)
    for reason in ("", "no", "    "):
        bad = people["appr"].post(f"/api/v1/versions/{v}/reject", json={"reason": reason})
        assert bad.status_code == 422
    done = people["appr"].post(f"/api/v1/versions/{v}/reject", json={"reason": "Step 3 is missing"})
    assert done.status_code == 200
    assert done.json()["versions"][0]["status"] == "rejected"
    assert done.json()["versions"][0]["reject_reason"] == "Step 3 is missing"
    told = people["hw"].get("/api/v1/notifications").json()["items"][0]["message"]
    assert "Step 3 is missing" in told
    assert hits(people["hw"], "printer") == []
    # The author revises: a new version starts from the rejected words.
    again = people["hw"].post(f"/api/v1/solutions/{s['id']}/versions")
    assert again.status_code == 201
    v2 = again.json()["versions"][-1]
    assert v2["number"] == 2 and v2["status"] == "draft" and v2["body"] == s["versions"][0]["body"]
    submit(people["hw"], v2["id"])
    assert approve(people["appr"], v2["id"]).status_code == 200


def test_a_version_is_reviewed_only_once(people):
    s = write(people["hw"])
    v = latest(s)
    submit(people["hw"], v)
    assert approve(people["appr"], v).status_code == 200
    assert approve(people["appr"], v).status_code == 409
    late = people["appr"].post(f"/api/v1/versions/{v}/reject", json={"reason": "too late now"})
    assert late.status_code == 409


def test_a_new_approved_version_replaces_the_old_one(people):
    s = published(people, title="Printer jam", body="Old steps: open tray 2")
    people["hw"].post(f"/api/v1/solutions/{s['id']}/versions")
    v2 = get(people["hw"], s["id"]).json()["versions"][-1]
    people["hw"].patch(
        f"/api/v1/versions/{v2['id']}", json={"title": "Printer jam v2", "body": "New steps: lift the lid"}
    )
    # While the new one is a draft or pending, the OLD approved text is what people find.
    assert hits(people["hw"], "tray")[0]["title"] == "Printer jam"
    submit(people["hw"], v2["id"])
    assert len(hits(people["hw"], "tray")) == 1 and hits(people["hw"], "lid") == []
    assert approve(people["appr"], v2["id"]).status_code == 200
    solution = get(people["hw"], s["id"]).json()
    assert [v["status"] for v in solution["versions"]] == ["superseded", "approved"]
    assert solution["title"] == "Printer jam v2" and solution["current_version_id"] == v2["id"]
    assert hits(people["hw"], "tray") == []  # the old words are gone from search
    assert len(hits(people["hw"], "lid")) == 1


def test_wrong_passwords_are_limited_like_sign_in(people):
    s = write(people["hw"])
    v = latest(s)
    submit(people["hw"], v)
    for _ in range(5):
        assert approve(people["appr"], v, "Wrong-password-9").status_code == 403
    blocked = approve(people["appr"], v, PASSWORD)  # even the right one has to wait
    assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "too_many_attempts"


def test_a_correct_password_clears_earlier_mistakes(people):
    first = write(people["hw"])
    second = write(people["hw"], title="Second")
    submit(people["hw"], latest(first))
    submit(people["hw"], latest(second))
    for _ in range(4):
        approve(people["appr"], latest(first), "Wrong-password-9")
    assert approve(people["appr"], latest(first)).status_code == 200
    for _ in range(4):
        approve(people["appr"], latest(second), "Wrong-password-9")
    assert approve(people["appr"], latest(second)).status_code == 200


# ---------- retire and restore ----------


def test_retiring_hides_it_from_search_and_needs_the_password(people):
    s = published(people)
    assert len(hits(people["hw"], "printer")) == 1
    assert retire(people["appr"], s["id"]).status_code == 403  # approvers do not retire
    assert retire(people["sw"], s["id"]).status_code == 404  # another team cannot even see it
    assert retire(people["hw"], s["id"], password="Wrong-password-9").status_code == 403
    assert retire(people["hw"], s["id"], reason="no").status_code == 422
    assert get(people["hw"], s["id"]).json()["status"] == "active"
    done = retire(people["hw"], s["id"])
    assert done.status_code == 200
    body = done.json()
    assert body["status"] == "retired" and body["retire_reason"] == "Printers replaced"
    assert body["can_restore"] is True and body["can_new_version"] is False
    assert hits(people["hw"], "printer") == [] and hits(people["boss"], "printer") == []
    assert people["hw"].get("/api/v1/solutions", params={"status": "retired"}).json()["total"] == 1
    assert people["hw"].get("/api/v1/solutions", params={"status": "active"}).json()["total"] == 0
    again = retire(people["hw"], s["id"])
    assert again.status_code == 409 and again.json()["error"]["code"] == "not_active"


def test_restoring_needs_a_new_approval(people):
    s = published(people)
    retire(people["hw"], s["id"], reason="Out of date")
    restored = people["hw2"].post(f"/api/v1/solutions/{s['id']}/restore")
    assert restored.status_code == 201
    v = restored.json()["versions"][-1]
    assert v["status"] == "draft" and v["number"] == 2 and restored.json()["status"] == "retired"
    assert hits(people["hw"], "printer") == []  # not live yet
    assert people["hw"].post(f"/api/v1/solutions/{s['id']}/restore").status_code == 409  # one is open
    submit(people["hw2"], v["id"])
    assert hits(people["hw"], "printer") == []  # still waiting for an approver
    assert approve(people["appr"], v["id"]).status_code == 200
    live = get(people["hw"], s["id"]).json()
    assert live["status"] == "active" and live["retired_at"] is None and live["retire_reason"] is None
    assert len(hits(people["hw"], "printer")) == 1


def test_restore_only_applies_to_retired_solutions(people):
    s = published(people)
    not_retired = people["hw"].post(f"/api/v1/solutions/{s['id']}/restore")
    assert not_retired.status_code == 409 and not_retired.json()["error"]["code"] == "not_retired"
    retire(people["hw"], s["id"], reason="Out of date")
    blocked = people["hw"].post(f"/api/v1/solutions/{s['id']}/versions")
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "solution_retired"


def test_a_solution_that_was_never_approved_cannot_be_retired(people):
    s = write(people["hw"])
    assert get(people["hw"], s["id"]).json()["can_retire"] is False


# ---------- documents ----------


def test_documents_of_the_four_types_can_be_attached(people):
    v = latest(write(people["hw"]))
    files = [
        ("steps.txt", b"plain text"),
        ("guide.pdf", PDF),
        ("how-to.docx", docx_bytes()),
        ("slides.pptx", pptx_bytes()),
    ]
    for name, content in files:
        response = upload(people["hw"], v, name, content)
        assert response.status_code == 201, (name, response.text)
        assert response.json()["name"] == name


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("old.doc", b"\xd0\xcf\x11\xe0"),  # old Word: can hide macros
        ("old.ppt", b"\xd0\xcf\x11\xe0"),
        ("run.exe", b"MZ\x90"),
        ("photo.png", b"\x89PNG\r\n\x1a\n"),  # allowed on complaints, not on solutions
        ("fake.docx", b"just some text"),  # content does not match the name
        ("fake.pptx", docx_bytes()),  # a Word file called pptx
        ("fake.pdf", b"not a pdf at all"),
        ("empty.txt", b""),
    ],
)
def test_wrong_documents_are_refused(people, name, content):
    v = latest(write(people["hw"]))
    response = upload(people["hw"], v, name, content)
    assert response.status_code == 400 and response.json()["error"]["code"] == "file_rejected"


def test_document_limits(people):
    v = latest(write(people["hw"]))
    for i in range(5):
        assert upload(people["hw"], v, f"f{i}.txt", b"x").status_code == 201
    assert upload(people["hw"], v, "f6.txt", b"x").json()["error"]["code"] == "too_many_files"


def test_a_document_that_is_too_big_is_refused(people):
    v = latest(write(people["hw"]))
    big = upload(people["hw"], v, "big.txt", b"x" * (1024 * 1024 + 1))
    assert big.status_code == 413 and big.json()["error"]["code"] == "file_too_large"


def test_only_the_author_changes_documents_of_a_draft(people):
    s = write(people["hw"])
    v = latest(s)
    assert upload(people["boss"], v, "a.txt", b"x").status_code == 403
    assert upload(people["hw2"], v, "a.txt", b"x").status_code == 404
    file_id = upload(people["hw"], v, "a.txt", b"x").json()["id"]
    assert people["boss"].delete(f"/api/v1/versions/{v}/files/{file_id}").status_code == 403
    assert people["hw"].delete(f"/api/v1/versions/{v}/files/{file_id}").status_code == 204
    assert people["hw"].delete(f"/api/v1/versions/{v}/files/{file_id}").status_code == 404
    assert get(people["hw"], s["id"]).json()["versions"][0]["files"] == []


def test_documents_follow_the_visibility_of_their_version(people):
    s = write(people["hw"])
    v = latest(s)
    file_id = upload(people["hw"], v, "steps.txt", b"private steps").json()["id"]
    url = f"/api/v1/solution-files/{file_id}"
    # While it is a draft only the author (and the super admin) can download it.
    assert people["hw"].get(url).content == b"private steps"
    assert people["hw2"].get(url).status_code == 404
    assert people["appr"].get(url).status_code == 404
    assert people["sw"].get(url).status_code == 404
    submit(people["hw"], v)
    approver = people["appr"].get(url)
    assert approver.status_code == 200 and approver.content == b"private steps"
    assert "attachment" in approver.headers["content-disposition"]
    assert approver.headers["x-content-type-options"] == "nosniff"
    assert people["sw"].get(url).status_code == 404  # the other team never
    assert people["emp"].get(url).status_code == 403


def test_a_new_version_keeps_the_documents(people):
    s = write(people["hw"])
    upload(people["hw"], latest(s), "steps.txt", b"keep me")
    submit(people["hw"], latest(s))
    approve(people["appr"], latest(s))
    people["hw"].post(f"/api/v1/solutions/{s['id']}/versions")
    v2 = get(people["hw"], s["id"]).json()["versions"][-1]
    assert [f["name"] for f in v2["files"]] == ["steps.txt"]
    copy_id = v2["files"][0]["id"]
    assert people["hw"].get(f"/api/v1/solution-files/{copy_id}").content == b"keep me"
    # Removing it from the new draft does not take it away from the approved version.
    assert people["hw"].delete(f"/api/v1/versions/{v2['id']}/files/{copy_id}").status_code == 204
    old = get(people["hw"], s["id"]).json()["versions"][0]["files"][0]["id"]
    assert people["hw"].get(f"/api/v1/solution-files/{old}").content == b"keep me"


# ---------- search ----------


def test_search_needs_every_word_and_ignores_case(people):
    published(people, title="Printer jam", body="Open tray 2 and remove the sheet")
    published(people, title="Mouse not working", body="Replace the batteries in the mouse")
    assert [h["title"] for h in hits(people["hw"], "TRAY remove")] == ["Printer jam"]
    assert hits(people["hw"], "tray batteries") == []
    assert len(hits(people["hw"], "the")) == 2
    assert hits(people["hw"], "nothing-like-this") == []


def test_search_only_finds_approved_current_versions(people):
    published(people, title="Approved one", body="alpha words")
    pending = write(people["hw"], title="Pending one", body="alpha words")
    submit(people["hw"], latest(pending))
    write(people["hw"], title="Draft one", body="alpha words")
    rejected = write(people["hw"], title="Rejected one", body="alpha words")
    submit(people["hw"], latest(rejected))
    people["appr"].post(
        f"/api/v1/versions/{latest(rejected)}/reject", json={"reason": "not good enough"}
    )
    assert [h["title"] for h in hits(people["hw"], "alpha")] == ["Approved one"]
    assert [h["title"] for h in hits(people["boss"], "alpha")] == ["Approved one"]


def test_search_ranks_title_matches_first_and_shows_a_snippet(people):
    published(people, title="Other", body="The printer is old " + "filler " * 40 + "end")
    published(people, title="Printer problems", body="short")
    found = hits(people["hw"], "printer")
    assert [h["title"] for h in found] == ["Printer problems", "Other"]
    assert found[0]["score"] > found[1]["score"]
    assert "printer" in found[1]["snippet"].lower()


def test_search_treats_wildcards_as_plain_characters(people):
    published(people, title="Disk 100% full", body="clean up")
    published(people, title="Normal", body="something else")
    assert [h["title"] for h in hits(people["hw"], "100%")] == ["Disk 100% full"]
    assert [h["title"] for h in hits(people["hw"], "%")] == ["Disk 100% full"]
    assert hits(people["hw"], "_") == []


def test_search_input_is_checked(people):
    assert people["hw"].get("/api/v1/search").status_code == 422
    assert people["hw"].get("/api/v1/search", params={"q": ""}).status_code == 422
    assert people["hw"].get("/api/v1/search", params={"q": "x" * 201}).status_code == 422
    assert people["hw"].get("/api/v1/search", params={"q": "   "}).status_code == 422


# ---------- list ----------


def test_the_list_shows_only_what_the_person_may_see(people):
    published(people, title="Published")
    write(people["hw"], title="My draft")
    write(people["hw2"], title="Their draft")

    def names(who, **params):
        rows = people[who].get("/api/v1/solutions", params=params).json()["items"]
        return sorted(r["title"] for r in rows)

    assert names("hw") == ["My draft", "Published"]
    assert names("hw2") == ["Published", "Their draft"]
    assert names("appr") == ["Published"]
    assert names("boss") == ["My draft", "Published", "Their draft"]
    assert names("hw", q="draft") == ["My draft"]
    assert names("hw", team="software") == []


def test_waiting_filter_and_paging(people):
    for i in range(3):
        submit(people["hw"], latest(write(people["hw"], title=f"Waiting {i}")))
    published(people, title="Done")
    waiting = people["appr"].get("/api/v1/solutions", params={"waiting": "true"}).json()
    assert waiting["total"] == 3
    page = people["appr"].get("/api/v1/solutions", params={"page": 2, "page_size": 2}).json()
    assert page["total"] == 4 and len(page["items"]) == 2
    assert people["hw"].get("/api/v1/solutions", params={"page": 0}).status_code == 422
    assert people["hw"].get("/api/v1/solutions", params={"team": "uncertain"}).status_code == 422


# ---------- link to a complaint ----------


def test_a_solution_can_be_written_from_a_complaint(people):
    c = raise_complaint(people["emp"], "Hardware", "Printer jam")
    s = write(people["hw"], complaint_id=c["id"])
    assert s["complaint_id"] == c["id"]
    # Approving it changes nothing on the complaint (decision: knowledge is separate).
    submit(people["hw"], latest(s))
    approve(people["appr"], latest(s))
    assert people["emp"].get(f"/api/v1/complaints/{c['id']}").json()["status"] == "NEW"


def test_the_complaint_link_is_checked(people):
    other = raise_complaint(people["emp"], "Omega", "Software thing")  # software: hw cannot see it
    post = people["hw"].post
    assert post("/api/v1/solutions", json=new_solution(complaint_id=other["id"])).status_code == 404
    assert post("/api/v1/solutions", json=new_solution(complaint_id=9999)).status_code == 404
    assert post("/api/v1/solutions", json=new_solution(complaint_id=0)).status_code == 422


# ---------- audit ----------


def test_the_important_steps_are_in_the_audit_log(people, db):
    s = published(people)
    retire(people["hw"], s["id"], reason="Out of date")
    actions = [
        a
        for a in db.scalars(select(AuditLog.action).order_by(AuditLog.id))
        if a.startswith(("solution.", "auth.stepup"))
    ]
    assert actions == [
        "solution.create",
        "solution.submit",
        "auth.stepup",
        "solution.approve",
        "auth.stepup",
        "solution.retire",
    ]


# ---------- contacts ----------

CONTACT = {
    "name": "Asha Rao",
    "position": "Hardware support",
    "email": "asha@example.invalid",
    "phone": "000-1",
    "sort_order": 2,
}


def test_everyone_reads_the_contacts_only_the_super_admin_edits(people):
    for who in ("emp", "hw", "appr", "sw"):
        assert people[who].post("/api/v1/contacts", json=CONTACT).status_code == 403, who
    created = people["boss"].post("/api/v1/contacts", json=CONTACT)
    assert created.status_code == 201
    contact_id = created.json()["id"]
    for who in ("emp", "hw", "appr", "boss"):
        assert [c["name"] for c in people[who].get("/api/v1/contacts").json()] == ["Asha Rao"]
    assert people["hw"].patch(f"/api/v1/contacts/{contact_id}", json=CONTACT).status_code == 403
    changed = people["boss"].patch(f"/api/v1/contacts/{contact_id}", json=CONTACT | {"name": "Asha R."})
    assert changed.json()["name"] == "Asha R."
    assert people["emp"].delete(f"/api/v1/contacts/{contact_id}").status_code == 403
    assert people["boss"].delete(f"/api/v1/contacts/{contact_id}").status_code == 204
    assert people["boss"].delete(f"/api/v1/contacts/{contact_id}").status_code == 404
    assert people["boss"].patch("/api/v1/contacts/0", json=CONTACT).status_code == 404


def test_contact_input_is_checked_and_listed_in_order(people):
    boss = people["boss"]
    assert boss.post("/api/v1/contacts", json={"name": "  "}).status_code == 422
    assert boss.post("/api/v1/contacts", json={"name": "x" * 101}).status_code == 422
    assert boss.post("/api/v1/contacts", json={"name": "x", "sort_order": -1}).status_code == 422
    assert boss.post("/api/v1/contacts", json={"name": "x", "role": "admin"}).status_code == 422
    boss.post("/api/v1/contacts", json={"name": "Second", "sort_order": 2})
    boss.post("/api/v1/contacts", json={"name": "First", "sort_order": 1})
    assert [c["name"] for c in boss.get("/api/v1/contacts").json()] == ["First", "Second"]


def test_contacts_need_sign_in(new_client):
    assert new_client().get("/api/v1/contacts").status_code == 401
