"""Complaints: POST/GET /api/v1/complaints, GET /api/v1/complaints/{id},
POST /api/v1/complaints/{id}/files and GET /api/v1/files/{id} (download).
Changing a complaint (support staff) is in manage.py."""

import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app import audit
from app.auth.deps import current_user
from app.complaints import uploads
from app.complaints.access import can_view, visible_to
from app.complaints.classify import guess_team
from app.complaints.workflow import complaint_out, log
from app.config import Settings
from app.db import get_db
from app.errors import ApiError
from app.models import AiDraft, Attachment, Complaint, IssueType, Role, Status, Team, User
from app.notifications.service import notify, team_staff
from app.schemas import ComplaintCreate, ComplaintOut, ComplaintPage, FileOut
from app.scanning import MalwareFound

router = APIRouter(prefix="/api/v1/complaints", tags=["complaints"])
files_router = APIRouter(prefix="/api/v1/files", tags=["files"])

WITH_DETAILS = (
    selectinload(Complaint.user),
    selectinload(Complaint.issue_type),
    selectinload(Complaint.action_by),
    selectinload(Complaint.attachments),
)
NOT_FOUND = ApiError(404, "not_found", "Complaint not found.")


def load_visible(db: Session, user: User, complaint_id: int, *, lock: bool = False) -> Complaint:
    """The complaint, or a 404 if it does not exist OR the user may not see it.
    Both cases look the same, so nobody can discover which numbers exist."""
    complaint = None
    if 0 < complaint_id < 2**31:
        query = select(Complaint).where(Complaint.id == complaint_id).options(*WITH_DETAILS)
        if lock:
            query = query.with_for_update(of=Complaint)
        complaint = db.scalars(query).first()
    if complaint is None or not can_view(user, complaint):
        raise NOT_FOUND
    return complaint


def limit_complaints(db: Session, user: User, config: Settings) -> None:
    """Day 9: one person cannot flood the queue (and the AI) with complaints.
    The user's row is locked so two requests at the same moment count correctly."""
    if config.complaints_per_hour <= 0:
        return
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    since = datetime.now(ZoneInfo("UTC")) - timedelta(hours=1)
    recent = db.scalar(
        select(func.count()).where(Complaint.user_id == user.id, Complaint.reported_on >= since)
    )
    if recent >= config.complaints_per_hour:
        raise ApiError(
            429, "too_many_complaints",
            f"You have raised {recent} complaints in the last hour. Please wait a little, "
            "or add details to one of your open complaints.",
        )


@router.post("", response_model=ComplaintOut, status_code=201)
def create_complaint(
    body: ComplaintCreate,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    issue_type = db.get(IssueType, body.issue_type_id)
    if issue_type is None or not issue_type.active:
        raise ApiError(
            422,
            "invalid_input",
            "Choose a valid issue type.",
            [{"field": "issue_type_id", "message": "Choose a valid issue type."}],
        )
    limit_complaints(db, user, request.app.state.settings)
    # Software and hardware types decide the team. "Other" is guessed from the words.
    team = issue_type.team
    if team == Team.UNCERTAIN:
        team = guess_team(body.description)
    complaint = Complaint(
        user_id=user.id,
        issue_type_id=issue_type.id,
        team=team,
        description=body.description,
    )
    db.add(complaint)
    db.flush()
    log(db, complaint, user, "status", None, Status.NEW, "Complaint raised")
    if request.app.state.settings.ai_enabled:
        # The AI worker writes a draft reply in the background (Day 8). Files added
        # in the next seconds are usually included, as the worker starts a moment later.
        db.add(AiDraft(complaint_id=complaint.id))
    notify(db, complaint, "complaint.created",
           f"New {issue_type.name} complaint #{complaint.id} from {user.full_name}.",
           team_staff(db, team), user)
    audit.record(
        db, request, "complaint.create", actor=user, target_type="complaint",
        target_id=complaint.id, detail={"issue_type": issue_type.name, "team": team},
    )
    db.commit()
    return complaint_out(user, load_visible(db, user, complaint.id))


def day_start(day: date, zone: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, tzinfo=zone)


def like_pattern(text: str) -> str:
    """Search text is matched literally: % and _ are not wildcards."""
    return "%" + re.sub(r"([\\%_])", r"\\\1", text) + "%"


def apply_filters(
    query: Select,
    *,
    status: Status | None,
    issue_type_id: int | None,
    team: Team | None,
    q: str | None,
    start: datetime | None,
    end: datetime | None,
    action_by_id: int | None,
) -> Select:
    if status:
        query = query.where(Complaint.status == status)
    if issue_type_id:
        query = query.where(Complaint.issue_type_id == issue_type_id)
    if team:
        query = query.where(Complaint.team == team)
    if start:
        query = query.where(Complaint.reported_on >= start)
    if end:
        query = query.where(Complaint.reported_on < end)
    if action_by_id:
        query = query.where(Complaint.action_by_id == action_by_id)
    if q:
        pattern = like_pattern(q)
        matches = [
            Complaint.description.ilike(pattern),
            Complaint.user_id.in_(select(User.id).where(User.full_name.ilike(pattern))),
        ]
        number = q.removeprefix("#")
        if number.isdigit() and int(number) < 2**31:  # "12" or "#12" is an Issue ID
            matches.append(Complaint.id == int(number))
        query = query.where(or_(*matches))
    return query


@router.get("", response_model=ComplaintPage)
def list_complaints(
    request: Request,
    page: int = Query(1, ge=1, le=10_000),
    page_size: int = Query(20, ge=1, le=100),
    status: Status | None = None,
    issue_type_id: int | None = Query(None, gt=0, lt=2**31),
    team: Team | None = None,
    q: str | None = Query(None, max_length=200),
    start_date: date | None = None,
    end_date: date | None = None,
    mine: bool = False,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Newest first. Dates are whole days (both included) in the office time zone.
    mine=true: only complaints where "Action by" is the person asking."""
    if user.role == Role.APPROVER:
        raise ApiError(403, "forbidden", "You cannot do this.")
    if start_date and end_date and start_date > end_date:
        raise ApiError(
            422, "invalid_input", "The start date must be on or before the end date.",
            [{"field": "start_date", "message": "Must be on or before the end date."}],
        )
    zone = ZoneInfo(request.app.state.settings.timezone)
    scope = apply_filters(
        visible_to(user, select(Complaint)),
        status=status,
        issue_type_id=issue_type_id,
        team=team,
        q=(q or "").strip() or None,
        start=day_start(start_date, zone) if start_date else None,
        end=day_start(end_date + timedelta(days=1), zone) if end_date else None,
        action_by_id=user.id if mine else None,
    )
    total = db.scalar(select(func.count()).select_from(scope.subquery()))
    rows = db.scalars(
        scope.options(*WITH_DETAILS)
        .order_by(Complaint.reported_on.desc(), Complaint.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ComplaintPage(
        items=[complaint_out(user, row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{complaint_id}", response_model=ComplaintOut)
def get_complaint(
    complaint_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return complaint_out(user, load_visible(db, user, complaint_id))


@router.post("/{complaint_id}/files", response_model=FileOut, status_code=201)
def upload_file(
    complaint_id: int,
    file: UploadFile,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    config: Settings = request.app.state.settings
    # The row is locked so two uploads at once cannot exceed the file limit.
    complaint = load_visible(db, user, complaint_id, lock=True)
    if complaint.status == Status.CLOSED:
        raise ApiError(409, "complaint_closed", "This complaint is closed.")
    if len(complaint.attachments) >= config.max_files_per_complaint:
        raise ApiError(
            409,
            "too_many_files",
            f"A complaint can have at most {config.max_files_per_complaint} files.",
        )
    try:
        stored = uploads.save_upload(file, config)
    except MalwareFound:
        audit.record(
            db, request, "file.blocked", actor=user, target_type="complaint",
            target_id=complaint.id,
        )
        db.commit()
        raise
    try:
        attachment = Attachment(
            complaint_id=complaint.id,
            original_name=stored.original_name,
            content_type=stored.content_type,
            size_bytes=stored.size,
            sha256=stored.sha256,
            stored_name=stored.stored_name,
            uploaded_by_id=user.id,
        )
        db.add(attachment)
        db.flush()
        audit.record(
            db, request, "file.upload", actor=user, target_type="complaint",
            target_id=complaint.id, detail={"file_id": attachment.id, "size": stored.size},
        )
        db.commit()
    except BaseException:
        db.rollback()
        # No database row, so remove the file instead of leaving it behind.
        path = uploads.stored_path(config, stored.stored_name)
        if path:
            path.unlink(missing_ok=True)
        raise
    return FileOut.model_validate(attachment)


@files_router.get("/{file_id}")
def download_file(
    file_id: int,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    attachment = db.get(Attachment, file_id) if 0 < file_id < 2**31 else None
    if attachment is None or not can_view(user, attachment.complaint):
        raise ApiError(404, "not_found", "File not found.")
    path = uploads.stored_path(request.app.state.settings, attachment.stored_name)
    if path is None or not path.is_file():
        raise ApiError(404, "file_missing", "The file is no longer available.")
    audit.record(
        db, request, "file.download", actor=user, target_type="complaint",
        target_id=attachment.complaint_id, detail={"file_id": attachment.id},
    )
    db.commit()
    return FileResponse(
        path,
        media_type=attachment.content_type,
        filename=attachment.original_name,
        content_disposition_type="attachment",  # never shown inside the page
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )
