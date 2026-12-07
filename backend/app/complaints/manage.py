"""Support staff working on a complaint (Day 4):

PATCH /api/v1/complaints/{id}              team, issue type, priority, action by, remark
POST  /api/v1/complaints/{id}/status       move to the next status
GET   /api/v1/complaints/{id}/assignees    who can be set as "Action by"
GET   /api/v1/complaints/{id}/comments     messages (internal notes for staff only)
POST  /api/v1/complaints/{id}/comments
GET   /api/v1/complaints/{id}/history      every change
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import audit
from app.auth.deps import current_user
from app.complaints.access import can_manage, handler_roles
from app.complaints.router import WITH_DETAILS, load_visible
from app.complaints.workflow import STATUS_WORDS, complaint_out, log, set_status, staff_moves
from app.db import get_db
from app.errors import ApiError
from app.models import Comment, Complaint, HistoryEntry, IssueType, Status, Team, User
from app.notifications.service import handlers, notify, team_staff
from app.schemas import (
    CommentCreate,
    CommentOut,
    ComplaintOut,
    ComplaintUpdate,
    HistoryOut,
    StatusChange,
    UserRef,
)

router = APIRouter(prefix="/api/v1/complaints", tags=["complaint handling"])



def field_error(field: str, message: str) -> ApiError:
    return ApiError(422, "invalid_input", message, [{"field": field, "message": message}])


def load_managed(db: Session, user: User, complaint_id: int, version: int) -> Complaint:
    """Locked for the rest of the request, so two people cannot change it at once.
    `version` is what the person's screen showed: if the complaint has changed since,
    nothing is saved (409), so nobody silently overwrites someone else's work."""
    complaint = load_visible(db, user, complaint_id, lock=True)
    if not can_manage(user, complaint):
        raise ApiError(403, "forbidden", "Only the support team can change this complaint.")
    if complaint.version != version:
        raise ApiError(
            409,
            "stale_version",
            "Someone else changed this complaint. Reload it and try again.",
        )
    return complaint


def is_handler(person: User | None, team: str) -> bool:
    return person is not None and person.active and person.role in handler_roles(team)


def reload(db: Session, user: User, complaint_id: int) -> ComplaintOut:
    """The saved complaint. No visibility check here on purpose: the user was
    allowed to change it a moment ago, and if they just moved it to another team
    they still need to see the result once (can_manage is then False)."""
    db.expire_all()
    complaint = db.scalars(
        select(Complaint).where(Complaint.id == complaint_id).options(*WITH_DETAILS)
    ).one()
    return complaint_out(user, complaint)


@router.patch("/{complaint_id}", response_model=ComplaintOut)
def update_complaint(
    complaint_id: int,
    body: ComplaintUpdate,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    complaint = load_managed(db, user, complaint_id, body.version)
    if complaint.status == Status.CLOSED:
        raise ApiError(409, "complaint_closed", "This complaint is closed. Reopen it first.")
    changes = body.model_dump(exclude_unset=True)
    changes.pop("version")
    changed: list[str] = []

    if "issue_type_id" in changes:
        issue_type = db.get(IssueType, changes["issue_type_id"])
        if issue_type is None or not issue_type.active:
            raise field_error("issue_type_id", "Choose a valid issue type.")
        if issue_type.id != complaint.issue_type_id:
            log(db, complaint, user, "issue_type", complaint.issue_type.name, issue_type.name)
            complaint.issue_type = issue_type
            changed.append("issue_type")
            # A software or hardware type also decides the team, unless the
            # team is given in the same request.
            if "team" not in changes and issue_type.team != Team.UNCERTAIN:
                changes["team"] = issue_type.team

    if "team" in changes and changes["team"] != complaint.team:
        log(db, complaint, user, "team", complaint.team, changes["team"])
        complaint.team = changes["team"]
        changed.append("team")
        # The person working on it may not belong to the new team.
        if complaint.action_by and not is_handler(complaint.action_by, complaint.team):
            log(db, complaint, user, "action_by", complaint.action_by.full_name, None,
                "Moved to another team")
            complaint.action_by = None
            if complaint.status == Status.ASSIGNED:
                set_status(db, complaint, user, Status.NEW, "Moved to another team")
        notify(db, complaint, "complaint.moved",
               f"Complaint #{complaint.id} was moved to your team by {user.full_name}.",
               team_staff(db, complaint.team), user)

    if "priority" in changes and changes["priority"] != complaint.priority:
        log(db, complaint, user, "priority", complaint.priority, changes["priority"])
        complaint.priority = changes["priority"]
        changed.append("priority")

    if "action_by_id" in changes and changes["action_by_id"] != complaint.action_by_id:
        person = db.get(User, changes["action_by_id"])
        if not is_handler(person, complaint.team):
            raise field_error("action_by_id", "Choose someone from the team that handles it.")
        old_name = complaint.action_by.full_name if complaint.action_by else None
        log(db, complaint, user, "action_by", old_name, person.full_name)
        complaint.action_by = person
        changed.append("action_by")
        notify(db, complaint, "complaint.assigned",
               f"Complaint #{complaint.id} was assigned to you by {user.full_name}.",
               [person], user)
        if complaint.status in (Status.NEW, Status.REOPENED):
            set_status(db, complaint, user, Status.ASSIGNED)

    if "remark" in changes:
        remark = changes["remark"] or None
        if remark != complaint.remark:
            log(db, complaint, user, "remark", complaint.remark, remark)
            complaint.remark = remark
            changed.append("remark")

    if changed:
        audit.record(
            db, request, "complaint.update", actor=user, target_type="complaint",
            target_id=complaint.id, detail={"fields": changed},
        )
        db.commit()
    return reload(db, user, complaint.id)


@router.post("/{complaint_id}/status", response_model=ComplaintOut)
def change_status(
    complaint_id: int,
    body: StatusChange,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    complaint = load_managed(db, user, complaint_id, body.version)
    old = complaint.status
    if body.status not in staff_moves(old):
        raise ApiError(
            409,
            "invalid_status_move",
            f'A complaint cannot go from "{STATUS_WORDS[old]}" to "{STATUS_WORDS[body.status]}".',
        )
    if body.status == Status.ASSIGNED and complaint.action_by is None:
        log(db, complaint, user, "action_by", None, user.full_name)
        complaint.action_by = user  # "Take it": the person pressing the button
    if body.status == Status.RESOLVED and not complaint.remark:
        raise ApiError(
            409, "remark_required", "Write the remark (action taken) before resolving."
        )
    set_status(db, complaint, user, body.status, body.note or None)
    audit.record(
        db, request, "complaint.status", actor=user, target_type="complaint",
        target_id=complaint.id, detail={"from": old, "to": body.status},
    )
    db.commit()
    return reload(db, user, complaint.id)


@router.get("/{complaint_id}/assignees", response_model=list[UserRef])
def assignees(complaint_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    complaint = load_visible(db, user, complaint_id)
    if not can_manage(user, complaint):
        raise ApiError(403, "forbidden", "Only the support team can see this.")
    return db.scalars(
        select(User)
        .where(User.active, User.role.in_(handler_roles(complaint.team)))
        .order_by(User.full_name)
    ).all()


@router.get("/{complaint_id}/comments", response_model=list[CommentOut])
def list_comments(
    complaint_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    complaint = load_visible(db, user, complaint_id)
    query = (
        select(Comment)
        .where(Comment.complaint_id == complaint.id)
        .options(selectinload(Comment.author))
        .order_by(Comment.created_at, Comment.id)
    )
    if not can_manage(user, complaint):
        query = query.where(Comment.internal.is_(False))  # employees never see notes
    return db.scalars(query).all()


@router.post("/{complaint_id}/comments", response_model=CommentOut, status_code=201)
def add_comment(
    complaint_id: int,
    body: CommentCreate,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    complaint = load_visible(db, user, complaint_id)
    if body.internal and not can_manage(user, complaint):
        raise ApiError(403, "forbidden", "Only the support team can write internal notes.")
    if complaint.status == Status.CLOSED:
        raise ApiError(409, "complaint_closed", "This complaint is closed.")
    comment = Comment(
        complaint_id=complaint.id, author_id=user.id, text=body.text, internal=body.internal
    )
    db.add(comment)
    db.flush()
    tell_about_comment(db, complaint, user, body.internal)
    audit.record(
        db, request, "complaint.comment", actor=user, target_type="complaint",
        target_id=complaint.id, detail={"comment_id": comment.id, "internal": body.internal},
    )
    db.commit()
    db.refresh(comment)
    return comment


def tell_about_comment(db: Session, complaint: Complaint, author: User, internal: bool) -> None:
    kind = "complaint.comment"
    staff_message = f"{author.full_name} wrote on complaint #{complaint.id}."
    if internal:  # never to the employee
        notify(db, complaint, kind, f"Internal note on complaint #{complaint.id} from "
               f"{author.full_name}.", [complaint.action_by], author)
    elif author.id == complaint.user_id:
        notify(db, complaint, kind, staff_message, handlers(db, complaint), author)
    else:
        notify(db, complaint, kind, f"New message from the support team on your complaint "
               f"#{complaint.id}.", [complaint.user], author)
        if complaint.action_by and complaint.action_by.id != complaint.user_id:
            notify(db, complaint, kind, staff_message, [complaint.action_by], author)


@router.get("/{complaint_id}/history", response_model=list[HistoryOut])
def history(complaint_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    complaint = load_visible(db, user, complaint_id)
    return db.scalars(
        select(HistoryEntry)
        .where(HistoryEntry.complaint_id == complaint.id)
        .options(selectinload(HistoryEntry.actor))
        .order_by(HistoryEntry.at, HistoryEntry.id)
    ).all()
