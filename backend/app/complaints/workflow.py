"""Status rules and the change history. The ONLY place a status may change.

    NEW -> ASSIGNED -> IN_PROGRESS <-> WAITING_FOR_EMPLOYEE
                           |  ^
                           |  +-- WAITING_FOR_APPROVAL (a drafted resolution awaits an approver)
                           v
                       RESOLVED -> CLOSED
                           |          |
                           +--> REOPENED --> ASSIGNED or IN_PROGRESS

    ESCALATED can be entered from any open status and goes back to ASSIGNED or
    IN_PROGRESS. Every move is written to the history.
"""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.complaints.access import can_manage
from app.models import Complaint, HistoryEntry, Status, User
from app.schemas import ComplaintOut

# Every legal move. Ordered: the first is the usual next step, shown first on screen.
TRANSITIONS: dict[str, tuple[Status, ...]] = {
    Status.NEW: (Status.ASSIGNED, Status.ESCALATED),
    Status.ASSIGNED: (Status.IN_PROGRESS, Status.ESCALATED),
    Status.IN_PROGRESS: (
        Status.RESOLVED,
        Status.WAITING_FOR_EMPLOYEE,
        Status.WAITING_FOR_APPROVAL,
        Status.ESCALATED,
    ),
    Status.WAITING_FOR_EMPLOYEE: (Status.IN_PROGRESS, Status.ESCALATED),
    Status.WAITING_FOR_APPROVAL: (Status.RESOLVED, Status.IN_PROGRESS, Status.ESCALATED),
    Status.ESCALATED: (Status.ASSIGNED, Status.IN_PROGRESS),
    Status.RESOLVED: (Status.CLOSED, Status.REOPENED),
    Status.CLOSED: (Status.REOPENED,),
    Status.REOPENED: (Status.ASSIGNED, Status.IN_PROGRESS, Status.ESCALATED),
}

# These happen only through the approval steps (a draft is submitted, approved
# or rejected), never by pressing a status button. The approval module that
# does this arrives with the knowledge work.
SYSTEM_ONLY: set[tuple[Status, Status]] = {
    (Status.IN_PROGRESS, Status.WAITING_FOR_APPROVAL),
    (Status.WAITING_FOR_APPROVAL, Status.RESOLVED),
    (Status.WAITING_FOR_APPROVAL, Status.IN_PROGRESS),
}


def staff_moves(status: Status) -> tuple[Status, ...]:
    """The moves a support person may make by hand from this status."""
    return tuple(t for t in TRANSITIONS[status] if (status, t) not in SYSTEM_ONLY)


def log(
    db: Session,
    complaint: Complaint,
    actor: User | None,
    field: str,
    old: str | None,
    new: str | None,
    note: str | None = None,
) -> None:
    db.add(
        HistoryEntry(
            complaint_id=complaint.id,
            actor_id=actor.id if actor else None,
            field=field,
            old_value=old,
            new_value=new,
            note=note,
        )
    )


def set_status(
    db: Session, complaint: Complaint, actor: User, new: Status, note: str | None = None
) -> None:
    """Caller has already checked that the move is allowed."""
    log(db, complaint, actor, "status", complaint.status, new, note)
    complaint.status = new
    if new == Status.RESOLVED:
        complaint.resolved_on = datetime.now(UTC)
    elif new == Status.REOPENED:
        complaint.resolved_on = None


def complaint_out(user: User, complaint: Complaint) -> ComplaintOut:
    out = ComplaintOut.model_validate(complaint)
    out.can_manage = can_manage(user, complaint)
    out.next_statuses = list(staff_moves(complaint.status)) if out.can_manage else []
    return out
