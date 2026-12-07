"""Reports (Day 6):

GET /api/v1/reports/complaints.xlsx?start_date=&end_date=   Excel: summary + one sheet per category
GET /api/v1/reports/complaints.docx?start_date=&end_date=   Word: complaints and action taken

Who: people with the "reports.view" permission (team admins, super admin).
What: complaints raised by users of the report department (SPIC), of the teams
the person handles, reported between the two dates (both included, office time).
"""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import audit
from app.auth.deps import require_permission
from app.complaints.access import ADMIN_TEAMS
from app.complaints.router import WITH_DETAILS, day_start
from app.config import Settings
from app.db import get_db
from app.errors import ApiError
from app.models import Complaint, IssueType, User
from app.reports import files

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])

MAX_ROWS = 20_000
TYPES = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def bad_dates(message: str) -> ApiError:
    return ApiError(422, "invalid_input", message, [{"field": "start_date", "message": message}])


def report(kind: str, start_date: date, end_date: date, request: Request, user: User, db: Session):
    config: Settings = request.app.state.settings
    if start_date > end_date:
        raise bad_dates("The start date must be on or before the end date.")
    if (end_date - start_date).days >= config.report_max_days:
        raise bad_dates(f"Choose a period of at most {config.report_max_days} days.")

    zone = ZoneInfo(config.timezone)
    teams = ADMIN_TEAMS.get(user.role, set())
    query = (
        select(Complaint)
        .join(Complaint.user)
        .where(
            Complaint.team.in_(teams),
            func.upper(User.department) == config.report_department.upper(),
            Complaint.reported_on >= day_start(start_date, zone),
            Complaint.reported_on < day_start(end_date + timedelta(days=1), zone),
        )
    )
    if db.scalar(select(func.count()).select_from(query.subquery())) > MAX_ROWS:
        raise bad_dates("Too many complaints for one file. Choose a shorter period.")
    rows = list(db.scalars(query.options(*WITH_DETAILS).order_by(Complaint.reported_on, Complaint.id)))

    # Every category gets a place, even with no complaints; inactive ones only if used.
    used = {c.issue_type.name for c in rows}
    categories = [
        t.name for t in db.scalars(select(IssueType).order_by(IssueType.id))
        if t.active or t.name in used
    ]
    period = files.Period(start_date, end_date, config.report_department, zone,
                          user.full_name, datetime.now(UTC))
    content = (files.excel if kind == "xlsx" else files.word)(rows, categories, period)

    audit.record(
        db, request, "report.download", actor=user,
        detail={"format": kind, "start": str(start_date), "end": str(end_date), "rows": len(rows)},
    )
    db.commit()
    name = f"smartdesk-report-{config.report_department}-{start_date}-to-{end_date}.{kind}"
    return Response(
        content,
        media_type=TYPES[kind],
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/complaints.xlsx")
def excel_report(
    start_date: date,
    end_date: date,
    request: Request,
    user: User = Depends(require_permission("reports.view")),
    db: Session = Depends(get_db),
):
    return report("xlsx", start_date, end_date, request, user, db)


@router.get("/complaints.docx")
def word_report(
    start_date: date,
    end_date: date,
    request: Request,
    user: User = Depends(require_permission("reports.view")),
    db: Session = Depends(get_db),
):
    return report("docx", start_date, end_date, request, user, db)
