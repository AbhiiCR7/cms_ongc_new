"""Day 6: Word and Excel reports. Opens the real files and checks what is inside."""

import io
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from docx import Document
from openpyxl import load_workbook
from sqlalchemy import select, update

from app.models import AuditLog, Complaint, Role
from app.reports.files import cell_text, sheet_name
from tests.test_complaints import raise_complaint
from tests.test_workflow import move

IST = ZoneInfo("Asia/Kolkata")
XLSX = "/api/v1/reports/complaints.xlsx"
DOCX = "/api/v1/reports/complaints.docx"
TODAY = datetime.now(IST).date()
# Covers "now" with room on both sides, and stays inside the one-year limit.
WIDE = {"start_date": str(TODAY - timedelta(days=30)), "end_date": str(TODAY + timedelta(days=1))}


@pytest.fixture
def world(signed_in):
    """A SPIC employee and a G&G employee, both team admins, the super admin."""
    return {
        "spic": signed_in("spic", department="SPIC"),
        "gg": signed_in("gg", department="G&G"),
        "hw": signed_in("hw", Role.HARDWARE_ADMIN),
        "sw": signed_in("sw", Role.SOFTWARE_ADMIN),
        "boss": signed_in("boss", Role.SUPER_ADMIN),
        "appr": signed_in("appr", Role.APPROVER),
    }


def sheets(response) -> dict[str, list[list]]:
    assert response.status_code == 200, response.text
    book = load_workbook(io.BytesIO(response.content))
    return {ws.title: [[c.value for c in row] for row in ws.iter_rows()] for ws in book.worksheets}


def set_reported(db, complaint_id: int, moment: datetime):
    db.execute(update(Complaint).where(Complaint.id == complaint_id).values(reported_on=moment))
    db.commit()


# ---------- who may download ----------


@pytest.mark.parametrize("path", [XLSX, DOCX])
def test_only_team_admins_and_super_admin_may_download(world, new_client, path):
    for who in ("hw", "sw", "boss"):
        assert world[who].get(path, params=WIDE).status_code == 200, who
    for who in ("spic", "gg", "appr"):
        assert world[who].get(path, params=WIDE).status_code == 403, who
    assert new_client().get(path, params=WIDE).status_code == 401


def test_download_headers(world):
    response = world["boss"].get(XLSX, params={"start_date": "2026-12-01", "end_date": "2026-12-05"})
    assert response.headers["content-disposition"] == (
        'attachment; filename="smartdesk-report-SPIC-2026-12-01-to-2026-12-05.xlsx"'
    )
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["content-type"].startswith("application/vnd.openxmlformats")


# ---------- what is in the file ----------


def test_summary_and_one_sheet_per_category_even_when_empty(world):
    raise_complaint(world["spic"], "Omega", "Licence error")
    raise_complaint(world["spic"], "Hardware", "Mouse")
    book = sheets(world["boss"].get(XLSX, params=WIDE))
    names = list(book)
    assert names[0] == "Summary"
    seven = names[1:]
    assert sorted(seven) == sorted(["Omega", "Paradigm", "Geotomo", "HRS", "CSSW", "Hardware", "Other"])
    for name in seven:
        header = book[name][0]
        assert header[:8] == ["Issue ID", "User", "Issue Type", "Complaint Description",
                              "Status", "Reported On", "Remarks", "Action By"]
    omega = book["Omega"]
    assert omega[1][0] == 1 and omega[1][1] == "Spic" and omega[1][3] == "Licence error"
    assert omega[1][4] == "New" and omega[1][8] == "SPIC"
    assert book["Paradigm"][1][0] == "No complaints in this period."  # empty, still there


def test_summary_counts(world):
    a = raise_complaint(world["spic"], "Omega", "one")
    raise_complaint(world["spic"], "Omega", "two")
    raise_complaint(world["spic"], "Paradigm", "three")
    assert move(world["sw"], a["id"], "ASSIGNED").status_code == 200
    summary = sheets(world["boss"].get(XLSX, params=WIDE))["Summary"]
    table = {row[0]: row[1:] for row in summary if row[0]}
    assert table["Omega"] == [2, 2, 0, 0]
    assert table["Paradigm"] == [1, 1, 0, 0]
    assert table["Hardware"] == [0, 0, 0, 0]
    assert table["All categories"] == [3, 3, 0, 0]
    assert any("Department: SPIC" in str(r[0]) for r in summary)


def test_only_spic_complaints(world):
    raise_complaint(world["spic"], "Omega", "mine")
    raise_complaint(world["gg"], "Omega", "other department")
    omega = sheets(world["boss"].get(XLSX, params=WIDE))["Omega"]
    assert [r[3] for r in omega if r[0] != "Issue ID"] == ["mine"]


def test_department_match_ignores_case(world, signed_in):
    lower = signed_in("lower", department="spic")
    raise_complaint(lower, "Omega", "lowercase department")
    omega = sheets(world["boss"].get(XLSX, params=WIDE))["Omega"]
    assert omega[1][3] == "lowercase department"


def test_admins_get_only_their_teams(world):
    raise_complaint(world["spic"], "Omega", "software one")
    raise_complaint(world["spic"], "Hardware", "hardware one")
    raise_complaint(world["spic"], "Other", "I need help please")  # uncertain: both teams
    def texts(who):
        book = sheets(world[who].get(XLSX, params=WIDE))
        return sorted(r[3] for name, rows in book.items() if name != "Summary" for r in rows[1:]
                      if r[0] != "No complaints in this period.")
    assert texts("hw") == ["I need help please", "hardware one"]
    assert texts("sw") == ["I need help please", "software one"]
    assert texts("boss") == ["I need help please", "hardware one", "software one"]


def test_word_report_has_the_rows_and_the_action_taken(world):
    c = raise_complaint(world["spic"], "Omega", "Licence error")
    url = f"/api/v1/complaints/{c['id']}"
    version = world["sw"].get(url).json()["version"]
    assert world["sw"].patch(url, json={"version": version, "remark": "Reinstalled licence"}).status_code == 200
    response = world["boss"].get(DOCX, params=WIDE)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/vnd.openxmlformats")
    doc = Document(io.BytesIO(response.content))
    text = " ".join(p.text for p in doc.paragraphs)
    assert "Department: SPIC" in text and "Made by Boss" in text
    cells = [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
    assert "Licence error" in cells and "Reinstalled licence" in cells and "Omega" in cells
    assert "Remarks" in cells and "Action By" in cells


def test_word_report_for_an_empty_period(world):
    doc = Document(io.BytesIO(world["boss"].get(DOCX, params=WIDE).content))
    assert any("No complaints in this period." in p.text for p in doc.paragraphs)


# ---------- dates ----------


def test_date_range_is_inclusive_in_indian_time(world, db):
    spots = {  # complaint id -> moment (India time) and whether 1-12 to 2-12 includes it
        "before": datetime(2026, 11, 30, 23, 59, tzinfo=IST),
        "first_second": datetime(2026, 12, 1, 0, 0, tzinfo=IST),
        "last_minute": datetime(2026, 12, 2, 23, 59, tzinfo=IST),
        "after": datetime(2026, 12, 3, 0, 0, tzinfo=IST),
    }
    ids = {}
    for name, moment in spots.items():
        ids[name] = raise_complaint(world["spic"], "Omega", name)["id"]
        set_reported(db, ids[name], moment.astimezone(UTC))
    omega = sheets(world["boss"].get(XLSX, params={"start_date": "2026-12-01", "end_date": "2026-12-02"}))["Omega"]
    assert sorted(r[3] for r in omega[1:]) == ["first_second", "last_minute"]
    # Shown in India time too, not UTC.
    shown = {r[3]: r[5] for r in omega[1:]}
    assert shown == {"first_second": "01-12-2026 00:00", "last_minute": "02-12-2026 23:59"}


def test_one_day_report(world, db):
    c = raise_complaint(world["spic"], "Omega", "today")
    set_reported(db, c["id"], datetime(2026, 12, 5, 10, 0, tzinfo=IST))
    omega = sheets(world["boss"].get(XLSX, params={"start_date": "2026-12-05", "end_date": "2026-12-05"}))["Omega"]
    assert omega[1][3] == "today"


@pytest.mark.parametrize(
    "params",
    [
        {"start_date": "2026-12-05", "end_date": "2026-12-01"},  # backwards
        {"start_date": "2024-01-01", "end_date": "2026-12-01"},  # too long
        {"start_date": "2026-13-01", "end_date": "2026-12-01"},  # not a date
        {"start_date": "2026-12-01"},  # missing
        {},
    ],
)
def test_bad_dates_are_refused_before_any_file_is_made(world, db, params):
    response = world["boss"].get(XLSX, params=params)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_input"
    assert db.scalars(select(AuditLog).where(AuditLog.action == "report.download")).all() == []


# ---------- safety of the file contents ----------


@pytest.mark.parametrize(
    "text", ['=HYPERLINK("http://evil","click")', "+1+1", "-2+3", "@SUM(A1)", "\t=1+1"]
)
def test_spreadsheet_formulas_in_complaints_are_shown_as_text(world, text):
    c = world["spic"].post("/api/v1/complaints", json={
        "issue_type_id": next(t["id"] for t in world["spic"].get("/api/v1/issue-types").json() if t["name"] == "Omega"),
        "description": text + " x",
    })
    assert c.status_code == 201
    response = world["boss"].get(XLSX, params=WIDE)
    book = load_workbook(io.BytesIO(response.content))
    for sheet in book.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                assert cell.data_type != "f", f"formula in {sheet.title}!{cell.coordinate}"
    desc = [r.value for r in book["Omega"]["D"]][1]
    assert desc.startswith("'") and desc[1:].strip() == (text + " x").strip()


def test_cell_text_rules():
    assert cell_text("=1+1") == "'=1+1"
    assert cell_text("normal") == "normal"
    assert cell_text("a=b") == "a=b"
    assert cell_text(None) == "" and cell_text("") == ""
    assert cell_text("bad\x07char") == "badchar"


def test_names_that_excel_would_reject_are_made_safe():
    used: set[str] = set()
    assert sheet_name("Summary", used) == "Summary 2"  # cannot clash with the first sheet
    assert sheet_name("a/b:c*d?[e]", used) == "a b c d  e"
    assert len(sheet_name("x" * 100, used)) <= 31
    assert sheet_name("Same", used) == "Same" and sheet_name("same", used) == "same 2"


def test_control_characters_do_not_break_the_files(world):
    world["spic"].post("/api/v1/complaints", json={
        "issue_type_id": next(t["id"] for t in world["spic"].get("/api/v1/issue-types").json() if t["name"] == "Omega"),
        "description": "bell\x07 and form\x0c feed",
    })
    assert world["boss"].get(XLSX, params=WIDE).status_code == 200
    assert world["boss"].get(DOCX, params=WIDE).status_code == 200
    omega = sheets(world["boss"].get(XLSX, params=WIDE))["Omega"]
    assert omega[1][3] == "bell and form feed"


def test_download_is_in_the_audit_log_without_complaint_text(world, db):
    raise_complaint(world["spic"], "Omega", "secret words")
    world["boss"].get(XLSX, params=WIDE)
    entry = db.scalars(select(AuditLog).where(AuditLog.action == "report.download")).one()
    assert entry.actor_username == "boss"
    assert entry.detail == {
        "format": "xlsx", "start": WIDE["start_date"], "end": WIDE["end_date"], "rows": 1
    }
    assert "secret" not in str(entry.detail)


def test_a_category_switched_off_still_appears_if_it_has_complaints(world, db):
    from app.models import IssueType

    raise_complaint(world["spic"], "HRS", "old complaint")
    db.execute(update(IssueType).where(IssueType.name == "HRS").values(active=False))
    db.execute(update(IssueType).where(IssueType.name == "CSSW").values(active=False))
    db.commit()
    names = list(sheets(world["boss"].get(XLSX, params=WIDE)))
    assert "HRS" in names and "CSSW" not in names
