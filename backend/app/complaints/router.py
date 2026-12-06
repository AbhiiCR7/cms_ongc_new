"""Complaints: POST/GET /api/complaints, GET /api/complaints/{id},
POST /api/complaints/{id}/files and GET /api/files/{id} (download)."""

from fastapi import APIRouter, Depends, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app import audit
from app.auth.deps import current_user
from app.complaints import uploads
from app.complaints.access import can_view, visible_to
from app.complaints.classify import guess_team
from app.config import Settings
from app.db import get_db
from app.errors import ApiError
from app.models import Attachment, Complaint, IssueType, Role, Status, Team, User
from app.schemas import ComplaintCreate, ComplaintOut, ComplaintPage, FileOut

router = APIRouter(prefix="/api/complaints", tags=["complaints"])
files_router = APIRouter(prefix="/api/files", tags=["files"])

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
    audit.record(
        db, request, "complaint.create", actor=user, target_type="complaint",
        target_id=complaint.id, detail={"issue_type": issue_type.name, "team": team},
    )
    db.commit()
    return ComplaintOut.model_validate(load_visible(db, user, complaint.id))


@router.get("", response_model=ComplaintPage)
def list_complaints(
    page: int = Query(1, ge=1, le=10_000),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if user.role == Role.APPROVER:
        raise ApiError(403, "forbidden", "You cannot do this.")
    scope = visible_to(user, select(Complaint))
    total = db.scalar(select(func.count()).select_from(scope.subquery()))
    rows = db.scalars(
        scope.options(*WITH_DETAILS)
        .order_by(Complaint.reported_on.desc(), Complaint.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ComplaintPage(
        items=[ComplaintOut.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{complaint_id}", response_model=ComplaintOut)
def get_complaint(
    complaint_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return ComplaintOut.model_validate(load_visible(db, user, complaint_id))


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
    stored = uploads.save_upload(file, config)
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
