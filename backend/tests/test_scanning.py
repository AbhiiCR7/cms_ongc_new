r"""Virus check of uploads. The scanner is faked here, except in the last tests,
which use the real Windows Defender and run only when asked:
    $env:SMARTDESK_REAL_SCAN="1"; .venv\Scripts\python -m pytest tests/test_scanning.py
(Windows will show a "threat found" message: that is the harmless EICAR test text.)"""

import io
import os
import subprocess
import zipfile

import pytest
from sqlalchemy import select

from app import scanning
from app.models import Attachment, AuditLog, Role
from tests.test_complaints import raise_complaint

TEXT = b"a normal text file"


@pytest.fixture
def scanner(test_settings, monkeypatch):
    """Switches scanning on and lets a test decide what the scanner answers."""
    monkeypatch.setattr(test_settings, "malware_scan", "defender")
    answer = {"code": 0, "out": b"found no threats.", "calls": 0}

    def run(command, **_):
        answer["calls"] += 1
        assert "-DisableRemediation" in command
        if "raise" in answer:
            raise answer["raise"]
        return subprocess.CompletedProcess(command, answer["code"], answer["out"], b"")

    monkeypatch.setattr(scanning.subprocess, "run", run)
    return answer


@pytest.fixture
def owner(signed_in):
    client = signed_in("asha")
    client.complaint_id = raise_complaint(client, "Hardware", "Printer jam")["id"]
    return client


def upload(client, content=TEXT, name="notes.txt"):
    return client.post(
        f"/api/v1/complaints/{client.complaint_id}/files", files={"file": (name, content)}
    )


def nothing_kept(db, settings):
    assert db.scalars(select(Attachment)).all() == []
    assert list(settings.upload_path.glob("*")) == []


def test_clean_file_is_scanned_and_stored(owner, scanner):
    assert upload(owner).status_code == 201
    assert scanner["calls"] == 1


def test_flagged_file_is_refused_removed_and_audited(owner, scanner, db, test_settings):
    scanner.update(code=2, out=b"Scanning x found 1 threats.")
    response = upload(owner)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "file_infected"
    nothing_kept(db, test_settings)
    assert db.scalar(select(AuditLog).where(AuditLog.action == "file.blocked")) is not None


@pytest.mark.parametrize(
    "broken",
    [
        {"code": 2, "out": b"CmdTool: Failed with hr = 0x80508023."},
        {"code": 1, "out": b""},
        {"raise": FileNotFoundError()},
        {"raise": subprocess.TimeoutExpired("scan", 1)},
    ],
)
def test_scanner_that_cannot_decide_refuses_the_file(owner, scanner, db, test_settings, broken):
    scanner.update(broken)
    response = upload(owner)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "scan_unavailable"
    nothing_kept(db, test_settings)


def test_solution_documents_are_scanned_too(signed_in, scanner, db):
    writer = signed_in("hw", Role.HARDWARE_ADMIN)
    solution = writer.post(
        "/api/v1/solutions", json={"title": "Jam", "team": "hardware", "body": "Open the cover."}
    ).json()
    scanner.update(code=2, out=b"found 1 threats.")
    response = writer.post(
        f"/api/v1/versions/{solution['versions'][0]['id']}/files",
        files={"file": ("guide.txt", TEXT)},
    )
    assert response.json()["error"]["code"] == "file_infected"
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "solution.file_blocked"))
    assert audit is not None


# --- the real scanner ---------------------------------------------------------

real = pytest.mark.skipif(
    os.environ.get("SMARTDESK_REAL_SCAN") != "1", reason="set SMARTDESK_REAL_SCAN=1 to run"
)
# The industry test text for antivirus programs, in halves so this file is not flagged.
EICAR = (r"X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-" + r"ANTIVIRUS-TEST-FILE!$H+H*").encode()


def pptx_hiding(payload: bytes) -> bytes:
    box = io.BytesIO()
    with zipfile.ZipFile(box, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("ppt/embeddings/test.com", payload)
    return box.getvalue()


@real
@pytest.mark.parametrize(
    ("name", "content"), [("virus.txt", EICAR), ("slides.pptx", pptx_hiding(EICAR))]
)
def test_real_defender_refuses_the_test_virus(
    owner, db, test_settings, monkeypatch, name, content
):
    monkeypatch.setattr(test_settings, "malware_scan", "defender")
    response = upload(owner, content, name)
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "file_infected"
    nothing_kept(db, test_settings)


@real
def test_real_defender_accepts_a_clean_file(owner, test_settings, monkeypatch):
    monkeypatch.setattr(test_settings, "malware_scan", "defender")
    assert upload(owner).status_code == 201
