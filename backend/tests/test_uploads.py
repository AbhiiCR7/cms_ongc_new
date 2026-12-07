import io
import zipfile

import pytest
from sqlalchemy import select, update

from app.complaints.uploads import clean_filename
from app.models import AuditLog, Complaint, Role
from tests.test_complaints import raise_complaint

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 40
PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
TEXT = "Error code 0x80070005 on login\r\nप्रिंटर काम नहीं कर रहा\n".encode()


def make_zip(names: list[str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in names:
            archive.writestr(name, "<x/>")
    return buffer.getvalue()


PPTX = make_zip(["[Content_Types].xml", "ppt/presentation.xml"])


def upload(client, complaint_id, name, content):
    return client.post(f"/api/v1/complaints/{complaint_id}/files", files={"file": (name, content)})


@pytest.fixture
def owner(signed_in):
    client = signed_in("asha")
    client.complaint_id = raise_complaint(client, "Hardware", "Printer jam")["id"]
    return client


@pytest.mark.parametrize(
    ("name", "content", "content_type"),
    [
        ("photo.JPG", JPEG, "image/jpeg"),
        ("photo.jpeg", JPEG, "image/jpeg"),
        ("screen.png", PNG, "image/png"),
        ("manual.pdf", PDF, "application/pdf"),
        ("slides.pptx", PPTX, "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
        ("notes.txt", TEXT, "text/plain"),
    ],
)
def test_allowed_files_upload_and_download_unchanged(owner, test_settings, name, content, content_type):
    response = upload(owner, owner.complaint_id, name, content)
    assert response.status_code == 201, response.text
    info = response.json()
    assert info == {"id": 1, "name": name, "content_type": content_type, "size": len(content)}

    download = owner.get(f"/api/v1/files/{info['id']}")
    assert download.status_code == 200
    assert download.content == content
    assert download.headers["content-type"].startswith(content_type)
    assert download.headers["x-content-type-options"] == "nosniff"
    assert download.headers["content-disposition"].startswith("attachment")

    stored = list(test_settings.upload_path.glob("*"))
    assert len(stored) == 1 and stored[0].name != name
    complaint = owner.get(f"/api/v1/complaints/{owner.complaint_id}").json()
    assert [f["name"] for f in complaint["files"]] == [name]


@pytest.mark.parametrize(
    ("name", "content", "code"),
    [
        ("virus.exe", b"MZ" + b"\x00" * 40, "file_rejected"),
        ("invoice.pdf.exe", PDF, "file_rejected"),
        ("program.pdf", b"MZ" + b"\x00" * 40, "file_rejected"),
        ("text-pretending.png", b"just text", "file_rejected"),
        ("png-pretending.jpg", PNG, "file_rejected"),
        ("archive.pptx", make_zip(["word/document.xml"]), "file_rejected"),
        ("broken.pptx", b"PK\x03\x04 not really a zip", "file_rejected"),
        ("binary.txt", b"abc\x00def", "file_rejected"),
        ("empty.txt", b"", "file_rejected"),
        ("noextension", PDF, "file_rejected"),
    ],
)
def test_bad_files_are_rejected_and_not_kept(owner, test_settings, name, content, code):
    response = upload(owner, owner.complaint_id, name, content)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == code
    assert list(test_settings.upload_path.glob("*")) == []


def test_too_large_file_is_rejected(owner, test_settings):
    big = b"a" * (test_settings.max_upload_bytes + 1)
    response = upload(owner, owner.complaint_id, "big.txt", big)
    assert response.status_code == 413
    assert list(test_settings.upload_path.glob("*")) == []


def test_huge_request_is_refused_before_reading(owner, test_settings):
    huge = b"a" * (test_settings.max_upload_bytes + 2 * 1024 * 1024)
    response = upload(owner, owner.complaint_id, "huge.txt", huge)
    assert response.status_code == 413


def test_file_limit_per_complaint(owner, test_settings):
    for n in range(test_settings.max_files_per_complaint):
        assert upload(owner, owner.complaint_id, f"note{n}.txt", TEXT).status_code == 201
    response = upload(owner, owner.complaint_id, "one-more.txt", TEXT)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "too_many_files"


def test_closed_complaint_takes_no_files(owner, db):
    db.execute(update(Complaint).values(status="CLOSED"))
    db.commit()
    assert upload(owner, owner.complaint_id, "late.txt", TEXT).status_code == 409


def test_dangerous_names_are_cleaned(owner):
    response = upload(owner, owner.complaint_id, "..\\..\\secret/../evil<name>.txt", TEXT)
    assert response.status_code == 201
    assert response.json()["name"] == "evilname.txt"


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("C:\\Users\\me\\photo.png", "photo.png"),
        ("../../etc/passwd.txt", "passwd.txt"),
        ("  . . ", "file"),
        ("a" * 300 + ".pdf", "a" * 146 + ".pdf"),
        ("bad\x00name.txt", "badname.txt"),
    ],
)
def test_clean_filename(raw, clean):
    assert clean_filename(raw) == clean


def test_other_employees_cannot_upload_or_download(owner, signed_in):
    file_id = upload(owner, owner.complaint_id, "notes.txt", TEXT).json()["id"]
    other = signed_in("ravi")
    assert upload(other, owner.complaint_id, "x.txt", TEXT).status_code == 404
    assert other.get(f"/api/v1/files/{file_id}").status_code == 404
    assert other.get("/api/v1/files/999").status_code == 404


def test_team_admin_can_download_but_other_team_cannot(owner, signed_in):
    file_id = upload(owner, owner.complaint_id, "notes.txt", TEXT).json()["id"]
    assert signed_in("hw", Role.HARDWARE_ADMIN).get(f"/api/v1/files/{file_id}").status_code == 200
    assert signed_in("sw", Role.SOFTWARE_ADMIN).get(f"/api/v1/files/{file_id}").status_code == 404


def test_missing_file_on_disk_gives_clear_404(owner, test_settings):
    file_id = upload(owner, owner.complaint_id, "notes.txt", TEXT).json()["id"]
    for path in test_settings.upload_path.glob("*"):
        path.unlink()
    response = owner.get(f"/api/v1/files/{file_id}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "file_missing"


def test_uploads_need_the_app_header(owner, app):
    from fastapi.testclient import TestClient

    plain = TestClient(app, cookies=owner.cookies)
    response = plain.post(
        f"/api/v1/complaints/{owner.complaint_id}/files", files={"file": ("n.txt", TEXT)}
    )
    assert response.status_code == 403


def test_uploads_and_downloads_are_audited(owner, db):
    file_id = upload(owner, owner.complaint_id, "notes.txt", TEXT).json()["id"]
    owner.get(f"/api/v1/files/{file_id}")
    actions = db.scalars(select(AuditLog.action)).all()
    assert "file.upload" in actions and "file.download" in actions
