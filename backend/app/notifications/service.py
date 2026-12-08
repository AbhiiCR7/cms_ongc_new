"""Who is told about what. Called inside the transaction that makes the change,
so a notification exists exactly when the change was saved (nothing is sent for
a change that was rolled back).

Each notification is saved twice:
- notifications:  the person's list (bell), kept with read/unread
- outbox_events:  picked up by live.py and pushed over the WebSocket
"""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.complaints.access import handler_roles
from app.models import Complaint, Notification, OutboxEvent, Role, User


def team_staff(db: Session, team: str) -> list[User]:
    """Active admins of the team. The super admin sees everything already and is
    not told about every single complaint."""
    roles = handler_roles(team) - {Role.SUPER_ADMIN}
    return list(db.scalars(select(User).where(User.active, User.role.in_(roles))))


def handlers(db: Session, complaint: Complaint) -> list[User]:
    """The person working on it, or the whole team while nobody is."""
    if complaint.action_by and complaint.action_by.active:
        return [complaint.action_by]
    return team_staff(db, complaint.team)


def notify(
    db: Session,
    complaint: Complaint | None,
    kind: str,
    message: str,
    recipients: Iterable[User | None],
    actor: User | None,  # None: the system (for example the AI worker)
    *,
    solution_id: int | None = None,
) -> int:
    """Never tells people about their own action. Returns how many were told."""
    people = {
        p.id: p for p in recipients
        if p is not None and p.active and (actor is None or p.id != actor.id)
    }
    for user_id in sorted(people):
        note = Notification(
            user_id=user_id,
            type=kind,
            complaint_id=complaint.id if complaint else None,
            solution_id=solution_id,
            message=message[:300],
        )
        db.add(note)
        db.flush()  # gives note.id
        db.add(
            OutboxEvent(
                user_id=user_id,
                type=kind,
                payload={
                    "type": kind,
                    "notification_id": note.id,
                    "complaint_id": complaint.id if complaint else None,
                    "solution_id": solution_id,
                    "message": note.message,
                },
            )
        )
    return len(people)
