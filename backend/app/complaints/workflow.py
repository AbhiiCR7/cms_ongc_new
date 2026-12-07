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
from app.notifications.service import notify
from app.schemas import ComplaintOut

STATUS_WORDS = {
    Status.NEW: "New",
    Status.ASSIGNED: "Assigned",
    Status.IN_PROGRESS: "In progress",
    Status.WAITING_FOR_EMPLOYEE: "Waiting for employee",
    Status.WAITING_FOR_APPROVAL: "Waiting for approval",
    Status.ESCALATED: "Escalated",
    Status.RESOLVED: "Resolved",
    Status.CLOSED: "Closed",
    Status.REOPENED: "Reopened",
}

# What the employee is told when their complaint reaches a status.
OWNER_MESSAGES = {
    Status.RESOLVED: "Your complaint #{id} has been resolved. Please confirm whether it is fixed.",
    Status.WAITING_FOR_EMPLOYEE: "The support team needs more information on your complaint #{id}.",
    Status.CLOSED: "Your complaint #{id} has been closed.",
}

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
    db: Session,
    complaint: Complaint,
    actor: User,
    new: Status,
    note: str | None = None,
    *,
    tell: bool = True,
) -> None:
    """Caller has already checked that the move is allowed. tell=False: the caller
    sends its own, more specific notifications."""
    log(db, complaint, actor, "status", complaint.status, new, note)
    complaint.status = new
    if new == Status.RESOLVED:
        complaint.resolved_on = datetime.now(UTC)
    elif new == Status.REOPENED:
        complaint.resolved_on = None
    if tell and new != Status.NEW:
        word = STATUS_WORDS[new]
        owner_message = OWNER_MESSAGES.get(new, "Your complaint #{id} is now: {word}.")
        kind = "complaint.resolved" if new == Status.RESOLVED else "complaint.status"
        notify(db, complaint, kind, owner_message.format(id=complaint.id, word=word),
               [complaint.user], actor)
        # The new assignee already gets "assigned to you" (manage.py).
        others_move = new != Status.ASSIGNED and complaint.action_by
        if others_move and complaint.action_by.id != complaint.user_id:
            notify(db, complaint, "complaint.status",
                   f"Complaint #{complaint.id} was moved to {word} by {actor.full_name}.",
                   [complaint.action_by], actor)


def complaint_out(user: User, complaint: Complaint) -> ComplaintOut:
    out = ComplaintOut.model_validate(complaint)
    out.can_manage = can_manage(user, complaint)
    out.next_statuses = list(staff_moves(complaint.status)) if out.can_manage else []
    # Only the person who raised it answers "Is it fixed?".
    out.can_confirm = complaint.user_id == user.id and complaint.status == Status.RESOLVED
    return out
