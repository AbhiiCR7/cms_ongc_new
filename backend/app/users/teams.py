"""Who belongs to the hardware and software teams (super admin only).

GET    /api/v1/teams
POST   /api/v1/teams/{id}/members        {"user_id": 5}
DELETE /api/v1/teams/{id}/members/{user_id}
"""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.auth.deps import require_permission
from app.complaints.access import handler_roles
from app.db import get_db
from app.errors import ApiError
from app.models import SupportTeam, TeamMember, User
from app.schemas import Input, TeamOut, UserRef

router = APIRouter(prefix="/api/v1/teams", tags=["teams"])
manager = require_permission("teams.manage")


class MemberAdd(Input):
    user_id: int


def team_out(db: Session, team: SupportTeam) -> TeamOut:
    members = db.scalars(
        select(User)
        .join(TeamMember, TeamMember.user_id == User.id)
        .where(TeamMember.team_id == team.id)
        .order_by(User.full_name)
    ).all()
    return TeamOut(
        id=team.id, key=team.key, name=team.name, members=[UserRef.model_validate(u) for u in members]
    )


def load_team(db: Session, team_id: int) -> SupportTeam:
    team = db.get(SupportTeam, team_id) if 0 < team_id < 2**31 else None
    if team is None or not team.active:
        raise ApiError(404, "not_found", "Team not found.")
    return team


@router.get("", response_model=list[TeamOut])
def list_teams(_: User = Depends(manager), db: Session = Depends(get_db)):
    teams = db.scalars(select(SupportTeam).where(SupportTeam.active).order_by(SupportTeam.id))
    return [team_out(db, team) for team in teams]


@router.post("/{team_id}/members", response_model=TeamOut, status_code=201)
def add_member(
    team_id: int,
    body: MemberAdd,
    request: Request,
    admin: User = Depends(manager),
    db: Session = Depends(get_db),
):
    team = load_team(db, team_id)
    person = db.get(User, body.user_id) if 0 < body.user_id < 2**31 else None
    if person is None or not person.active or person.role not in handler_roles(team.key):
        raise ApiError(
            422,
            "invalid_input",
            f"Choose an active {team.key} admin or the super admin.",
            [{"field": "user_id", "message": f"Not available for the {team.key} team."}],
        )
    db.add(TeamMember(team_id=team.id, user_id=person.id))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "already_member", "That person is already in the team.") from None
    audit.record(
        db, request, "team.member_add", actor=admin, target_type="team", target_id=team.id,
        detail={"user_id": person.id},
    )
    db.commit()
    return team_out(db, team)


@router.delete("/{team_id}/members/{user_id}", status_code=204)
def remove_member(
    team_id: int,
    user_id: int,
    request: Request,
    admin: User = Depends(manager),
    db: Session = Depends(get_db),
):
    team = load_team(db, team_id)
    member = db.get(TeamMember, (team.id, user_id)) if 0 < user_id < 2**31 else None
    if member is None:
        raise ApiError(404, "not_found", "That person is not in the team.")
    db.delete(member)
    audit.record(
        db, request, "team.member_remove", actor=admin, target_type="team", target_id=team.id,
        detail={"user_id": user_id},
    )
    db.commit()
    return Response(status_code=204)
