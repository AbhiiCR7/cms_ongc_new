"""Builds the Word and Excel report files from rows that are already filtered
and permission-checked (router.py). Nothing here reads the database."""

import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Cm, Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.complaints.workflow import STATUS_WORDS
from app.models import Complaint, Status

# The eight columns of the existing CMS table, in the same order, then extras.
LEGACY = ["Issue ID", "User", "Issue Type", "Complaint Description", "Status",
          "Reported On", "Remarks", "Action By"]
EXTRA = ["Department", "Team", "Priority", "Resolved On"]
OPEN = [s for s in Status if s not in (Status.RESOLVED, Status.CLOSED)]

# Characters Word and Excel files cannot hold (they are not allowed in XML).
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
# A cell starting with one of these is run as a formula by Excel/LibreOffice.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


@dataclass
class Period:
    start: date
    end: date
    department: str
    zone: ZoneInfo
    made_by: str
    made_at: datetime


def clean(value: str | None) -> str:
    return CONTROL.sub("", value or "")


def cell_text(value: str | None) -> str:
    """Text for a spreadsheet cell. Anything that looks like a formula is shown as
    text (a leading apostrophe), so a complaint saying "=HYPERLINK(...)" cannot run."""
    text = clean(value)
    return "'" + text if text.startswith(FORMULA_START) else text


def when(moment: datetime | None, zone: ZoneInfo) -> str:
    return moment.astimezone(zone).strftime("%d-%m-%Y %H:%M") if moment else ""


def row_of(c: Complaint, zone: ZoneInfo) -> list:
    return [
        c.id,
        c.user.full_name,
        c.issue_type.name,
        c.description,
        STATUS_WORDS[c.status],
        when(c.reported_on, zone),
        c.remark or "",
        c.action_by.full_name if c.action_by else "",
        c.user.department or "",
        c.team.title(),
        c.priority.title(),
        when(c.resolved_on, zone),
    ]


def counts(rows: list[Complaint]) -> dict[str, int]:
    return {
        "Total": len(rows),
        "Open": sum(c.status in OPEN for c in rows),
        "Resolved": sum(c.status == Status.RESOLVED for c in rows),
        "Closed": sum(c.status == Status.CLOSED for c in rows),
    }


def sheet_name(name: str, used: set[str]) -> str:
    """Excel sheet names: at most 31 characters, none of []:*?/\\ , unique."""
    base = re.sub(r"[\[\]:*?/\\]", " ", name).strip()[:28] or "Category"
    candidate, n = base, 2
    while candidate.lower() in used or candidate.lower() == "summary":
        candidate, n = f"{base} {n}", n + 1
    used.add(candidate.lower())
    return candidate


def period_lines(p: Period) -> list[str]:
    return [
        f"Department: {p.department}",
        f"Period: {p.start:%d-%m-%Y} to {p.end:%d-%m-%Y} (both days included, by reported date, "
        f"{p.zone.key} time)",
        f"Made by {p.made_by} on {when(p.made_at, p.zone)}",
    ]


HEADER_FILL = PatternFill("solid", fgColor="1F3A5F")
HEADER_FONT = Font(bold=True, color="FFFFFF")
WIDTHS = [9, 22, 14, 50, 16, 17, 40, 22, 14, 11, 10, 17]


def excel(rows: list[Complaint], categories: list[str], p: Period) -> bytes:
    """Summary sheet, then one sheet per category, also when it has no complaints."""
    book = Workbook()
    summary = book.active
    summary.title = "Summary"
    summary["A1"] = "SmartDesk complaint report"
    summary["A1"].font = Font(bold=True, size=14)
    for i, line in enumerate(period_lines(p), start=2):
        summary.cell(row=i, column=1, value=cell_text(line))

    by_category = {name: [c for c in rows if c.issue_type.name == name] for name in categories}
    heads = ["Category", "Total", "Open", "Resolved", "Closed"]
    top = 6
    for col, head in enumerate(heads, start=1):
        cell = summary.cell(row=top, column=col, value=head)
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
    for r, name in enumerate(categories, start=top + 1):
        summary.cell(row=r, column=1, value=cell_text(name))
        for col, value in enumerate(counts(by_category[name]).values(), start=2):
            summary.cell(row=r, column=col, value=value)
    total_row = top + 1 + len(categories)
    summary.cell(row=total_row, column=1, value="All categories").font = Font(bold=True)
    for col, value in enumerate(counts(rows).values(), start=2):
        summary.cell(row=total_row, column=col, value=value).font = Font(bold=True)
    summary.column_dimensions["A"].width = 24

    used: set[str] = set()
    for name in categories:
        sheet = book.create_sheet(sheet_name(name, used))
        for col, head in enumerate(LEGACY + EXTRA, start=1):
            cell = sheet.cell(row=1, column=col, value=head)
            cell.fill, cell.font = HEADER_FILL, HEADER_FONT
            sheet.column_dimensions[get_column_letter(col)].width = WIDTHS[col - 1]
        for r, complaint in enumerate(by_category[name], start=2):
            for col, value in enumerate(row_of(complaint, p.zone), start=1):
                cell = sheet.cell(row=r, column=col,
                                  value=value if isinstance(value, int) else cell_text(value))
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        if not by_category[name]:
            sheet.cell(row=2, column=1, value="No complaints in this period.")
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = f"A1:{get_column_letter(len(LEGACY + EXTRA))}1"

    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def word(rows: list[Complaint], categories: list[str], p: Period) -> bytes:
    """Complaints and the action taken, like the report of the existing CMS."""
    doc = Document()
    section = doc.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width, section.page_height = Cm(29.7), Cm(21.0)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, side, Cm(1.5))
    doc.styles["Normal"].font.size = Pt(9)

    doc.add_heading("SmartDesk complaint report", level=1)
    for line in period_lines(p):
        doc.add_paragraph(clean(line))

    doc.add_heading("Summary", level=2)
    table = doc.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    for cell, head in zip(table.rows[0].cells, ["Category", "Total", "Open", "Resolved", "Closed"]):
        cell.text = head
    for name in categories + ["All categories"]:
        subset = rows if name == "All categories" else [c for c in rows if c.issue_type.name == name]
        cells = table.add_row().cells
        cells[0].text = clean(name)
        for cell, value in zip(cells[1:], counts(subset).values()):
            cell.text = str(value)

    doc.add_heading("Complaints and action taken", level=2)
    if not rows:
        doc.add_paragraph("No complaints in this period.")
    else:
        table = doc.add_table(rows=1, cols=len(LEGACY))
        table.style = "Table Grid"
        for cell, head in zip(table.rows[0].cells, LEGACY):
            cell.text = head
        for complaint in rows:
            cells = table.add_row().cells
            for cell, value in zip(cells, row_of(complaint, p.zone)[: len(LEGACY)]):
                cell.text = clean(str(value))

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()
