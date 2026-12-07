"""The employee answers "Is it fixed?" on a resolved complaint (Day 6):

POST /api/v1/complaints/{id}/feedback   {version, solved, reason?}
  solved=true   -> CLOSED   ("Employee confirmed it is fixed")
  solved=false  -> REOPENED (reason required; also posted as a message so the
                             support team reads it in the conversation)
Only the person who raised the complaint may answer.
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app import audit
from app.auth.deps import current_user
from app.complaints.manage import reload
from app.complaints.router import load_visible
from app.complaints.workflow import set_status
from app.db import get_db
from app.errors import ApiError
from app.models import Comment, Status, User
from app.notifications.service import handlers, notify
from app.schemas import ComplaintOut, Feedback

router = APIRouter(prefix="/api/v1/complaints", tags=["complaint feedback"])


@router.post("/{complaint_id}/feedback", response_model=ComplaintOut)
def give_feedback(
    complaint_id: int,
    body: Feedback,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    complaint = load_visible(db, user, complaint_id, lock=True)
    if complaint.user_id != user.id:
        raise ApiError(
            403, "forbidden", "Only the person who raised this complaint can answer this."
        )
    if complaint.version != body.version:
        raise ApiError(
            409, "stale_version", "This complaint has just changed. Reload it and try again."
        )
    if complaint.status != Status.RESOLVED:
        raise ApiError(409, "not_resolved", "You can answer this only when the complaint is resolved.")

    told = handlers(db, complaint)
    if body.solved:
        set_status(db, complaint, user, Status.CLOSED, "Employee confirmed it is fixed", tell=False)
        notify(db, complaint, "complaint.closed",
               f"{user.full_name} confirmed complaint #{complaint.id} is fixed. It is now closed.",
               told, user)
    else:
        set_status(db, complaint, user, Status.REOPENED, body.reason, tell=False)
        db.add(Comment(complaint_id=complaint.id, author_id=user.id,
                       text=f"Not fixed: {body.reason}"))
        notify(db, complaint, "complaint.reopened",
               f"{user.full_name} reopened complaint #{complaint.id}: {body.reason[:120]}",
               told, user)
    audit.record(
        db, request, "complaint.feedback", actor=user, target_type="complaint",
        target_id=complaint.id, detail={"solved": body.solved},
    )
    db.commit()
    return reload(db, user, complaint.id)
