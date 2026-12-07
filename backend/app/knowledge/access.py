"""Who may see which solution and version. One place, used by every knowledge endpoint.

- Staff see the solutions of their own team (hardware admin: hardware; software admin:
  software; super admin and approvers: both).
- A draft is private to its author (and the super admin). Pending, approved, rejected
  and older versions are visible to everyone who may see the solution.
- Employees have no access in the pilot (they read approved answers through their
  own complaint, from Day 8).
"""

from sqlalchemy import Select, exists, false, or_, select, true

from app.models import Role, Solution, SolutionVersion, User, VersionStatus

TEAMS_BY_ROLE: dict[str, set[str]] = {
    Role.HARDWARE_ADMIN: {"hardware"},
    Role.SOFTWARE_ADMIN: {"software"},
    Role.SUPER_ADMIN: {"hardware", "software"},
    Role.APPROVER: {"hardware", "software"},
}
# Roles that write solutions: they work only inside their own team.
WRITER_ROLES = {Role.HARDWARE_ADMIN, Role.SOFTWARE_ADMIN, Role.SUPER_ADMIN}


def teams_of(user: User) -> set[str]:
    return TEAMS_BY_ROLE.get(user.role, set())


def can_see_solution(user: User, solution: Solution) -> bool:
    return solution.team in teams_of(user) and any(
        can_see_version(user, v) for v in solution.versions
    )


def can_see_version(user: User, version: SolutionVersion) -> bool:
    if version.solution.team not in teams_of(user):
        return False
    if version.status != VersionStatus.DRAFT:
        return True
    return version.author_id == user.id or user.role == Role.SUPER_ADMIN


def can_write(user: User, team: str) -> bool:
    """May this person write solutions for the team?"""
    return user.role in WRITER_ROLES and team in teams_of(user)


def visible_solutions(user: User, query: Select | None = None) -> Select:
    """Solutions of the person's teams that have at least one version they may see."""
    query = select(Solution) if query is None else query
    seen = exists().where(
        SolutionVersion.solution_id == Solution.id,
        or_(
            SolutionVersion.status != VersionStatus.DRAFT,
            SolutionVersion.author_id == user.id,
            true() if user.role == Role.SUPER_ADMIN else false(),
        ),
    )
    return query.where(Solution.team.in_(teams_of(user)), seen)
