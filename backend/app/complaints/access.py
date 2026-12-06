"""Who may see which complaint. One place, used by every complaint endpoint."""

from sqlalchemy import Select, false, or_

from app.models import Complaint, Role, Team, User

# Teams an admin works on. "uncertain" complaints are shared by both teams.
ADMIN_TEAMS: dict[str, set[str]] = {
    Role.HARDWARE_ADMIN: {Team.HARDWARE, Team.UNCERTAIN},
    Role.SOFTWARE_ADMIN: {Team.SOFTWARE, Team.UNCERTAIN},
    Role.SUPER_ADMIN: {Team.HARDWARE, Team.SOFTWARE, Team.UNCERTAIN},
}


def can_view(user: User, complaint: Complaint) -> bool:
    if complaint.user_id == user.id:
        return True
    return complaint.team in ADMIN_TEAMS.get(user.role, set())


def visible_to(user: User, query: Select) -> Select:
    """Restrict a complaints query to what this user may see."""
    teams = ADMIN_TEAMS.get(user.role, set())
    return query.where(
        or_(
            Complaint.user_id == user.id,
            Complaint.team.in_(teams) if teams else false(),
        )
    )


def can_manage(user: User, complaint: Complaint) -> bool:
    """Support staff of the complaint's team (or the super admin) may work on it."""
    return complaint.team in ADMIN_TEAMS.get(user.role, set())


def handler_roles(team: str) -> set[str]:
    """Roles of people who may be set as "Action by" for a team's complaint."""
    return {role for role, teams in ADMIN_TEAMS.items() if team in teams}
