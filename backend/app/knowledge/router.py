"""Solutions and knowledge (Day 7), all under /api/v1:

GET  /solutions, POST /solutions            list (paged), write a new one (first draft)
GET  /solutions/{id}                        the solution with the versions the person may see
POST /solutions/{id}/versions               start a new draft from the latest version
POST /solutions/{id}/retire                 hide it from search (password again)
POST /solutions/{id}/restore                start a new draft; it is live again once approved
PATCH /versions/{id}                        edit a draft (author only)
POST /versions/{id}/files, DELETE .../files/{file_id}   documents of a draft
POST /versions/{id}/submit | withdraw       draft -> pending, and back
POST /versions/{id}/approve | reject        an approver who is not the author
GET  /solution-files/{id}                   download a document
GET  /approvals                             versions waiting for the approver
GET  /search?q=                             keyword + meaning search over approved, current versions

A version is frozen from "pending" on. Changing the words means a new version, which
needs a new approval. Only the newest APPROVED version of an ACTIVE solution is searchable.
"""

from datetime import UTC, datetime

from collections.abc import Iterable

from fastapi import APIRouter, Depends, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app import audit
from app.ai import ai_client, retrieve
from app.auth.deps import current_user, has_permission, require_permission
from app.auth.stepup import confirm_password
from app.complaints import uploads
from app.complaints.access import can_manage
from app.complaints.router import like_pattern, load_visible
from app.config import Settings
from app.db import get_db
from app.errors import ApiError
from app.knowledge import access
from app.knowledge.schemas import (
    Approve,
    Reject,
    ReviewRow,
    Retire,
    SearchHit,
    SolutionCreate,
    SolutionFileOut,
    SolutionOut,
    SolutionPage,
    SolutionRow,
    VersionOut,
    VersionUpdate,
)
from app.models import (
    IndexState,
    RolePermission,
    Solution,
    SolutionFile,
    SolutionStatus,
    SolutionVersion,
    User,
    VersionStatus,
)
from app.notifications.service import notify
from app.schemas import UserRef
from app.scanning import MalwareFound

router = APIRouter(prefix="/api/v1", tags=["knowledge"])
view = require_permission("solutions.view")

OPEN = (VersionStatus.DRAFT, VersionStatus.PENDING)
WITH_VERSIONS = (
    selectinload(Solution.created_by),
    selectinload(Solution.versions).selectinload(SolutionVersion.author),
    selectinload(Solution.versions).selectinload(SolutionVersion.reviewed_by),
    selectinload(Solution.versions).selectinload(SolutionVersion.files),
)


def not_found(what: str = "Solution") -> ApiError:
    return ApiError(404, "not_found", f"{what} not found.")


def forbidden(message: str = "You cannot do this.") -> ApiError:
    return ApiError(403, "forbidden", message)


def require_writer(db: Session, user: User, team: str) -> None:
    if not (has_permission(db, user, "solutions.draft") and team in access.teams_of(user)):
        raise forbidden("You cannot write solutions for this team.")


def fetch_solution(db: Session, solution_id: int, *, lock: bool = False) -> Solution | None:
    if not 0 < solution_id < 2**31:
        return None
    query = select(Solution).where(Solution.id == solution_id).options(*WITH_VERSIONS)
    if lock:
        query = query.with_for_update(of=Solution)
    return db.scalars(query).first()


def load_solution(db: Session, user: User, solution_id: int, *, lock: bool = False) -> Solution:
    """404 when it does not exist OR the person may not see it (both look the same)."""
    solution = fetch_solution(db, solution_id, lock=lock)
    if solution is None or not access.can_see_solution(user, solution):
        raise not_found()
    return solution


def load_version(
    db: Session, user: User, version_id: int, *, lock: bool = False
) -> SolutionVersion:
    version = None
    if 0 < version_id < 2**31:
        query = (
            select(SolutionVersion)
            .where(SolutionVersion.id == version_id)
            .options(
                selectinload(SolutionVersion.solution).selectinload(Solution.versions),
                selectinload(SolutionVersion.author),
                selectinload(SolutionVersion.files),
            )
        )
        if lock:
            query = query.with_for_update(of=SolutionVersion)
        version = db.scalars(query).first()
    if version is None or not access.can_see_version(user, version):
        raise not_found("Version")
    return version


def open_version(solution: Solution) -> SolutionVersion | None:
    return next((v for v in solution.versions if v.status in OPEN), None)


def solution_out(db: Session, user: User, solution: Solution) -> SolutionOut:
    can_review = has_permission(db, user, "solutions.approve")
    can_draft = has_permission(db, user, "solutions.draft") and access.can_write(user, solution.team)
    can_retire = has_permission(db, user, "solutions.retire") and solution.team in access.teams_of(user)
    versions = []
    for v in solution.versions:
        if not access.can_see_version(user, v):
            continue
        out = VersionOut.model_validate(v)
        mine = v.author_id == user.id
        out.can_edit = out.can_submit = v.status == VersionStatus.DRAFT and mine
        out.can_withdraw = v.status == VersionStatus.PENDING and mine
        out.can_review = v.status == VersionStatus.PENDING and not mine and can_review
        versions.append(out)
    current = next((v for v in solution.versions if v.status == VersionStatus.APPROVED), None)
    idle = open_version(solution) is None
    return SolutionOut(
        id=solution.id,
        title=solution.title,
        team=solution.team,
        status=solution.status,
        complaint_id=solution.complaint_id,
        created_by=UserRef.model_validate(solution.created_by),
        created_at=solution.created_at,
        retired_at=solution.retired_at,
        retire_reason=solution.retire_reason,
        current_version_id=current.id if current else None,
        versions=versions,
        can_new_version=can_draft and idle and solution.status == SolutionStatus.ACTIVE,
        can_retire=can_retire and solution.status == SolutionStatus.ACTIVE and current is not None,
        can_restore=can_draft and idle and solution.status == SolutionStatus.RETIRED,
    )


def saved(db: Session, user: User, solution_id: int) -> SolutionOut:
    """The saved solution, after a change."""
    db.expire_all()
    return solution_out(db, user, fetch_solution(db, solution_id))


def log(db, request, action, user, solution, **detail):
    audit.record(
        db, request, action, actor=user, target_type="solution", target_id=solution.id,
        detail=detail or None,
    )


def approvers(db: Session) -> list[User]:
    return list(
        db.scalars(
            select(User)
            .join(RolePermission, RolePermission.role == User.role)
            .where(User.active, RolePermission.permission_code == "solutions.approve")
        )
    )


def copy_of(source: SolutionVersion, author: User, number: int) -> SolutionVersion:
    """A new draft with the same words and the same documents."""
    return SolutionVersion(
        solution_id=source.solution_id,
        number=number,
        title=source.title,
        body=source.body,
        status=VersionStatus.DRAFT,
        author_id=author.id,
        files=[
            SolutionFile(
                original_name=f.original_name, content_type=f.content_type,
                size_bytes=f.size_bytes, sha256=f.sha256, stored_name=f.stored_name,
                uploaded_by_id=author.id,
            )
            for f in source.files
        ],
    )


# ---------- solutions ----------


@router.get("/solutions", response_model=SolutionPage)
def list_solutions(
    page: int = Query(1, ge=1, le=10_000),
    page_size: int = Query(20, ge=1, le=100),
    status: SolutionStatus | None = None,
    team: str | None = Query(None, pattern="^(hardware|software)$"),
    q: str | None = Query(None, max_length=200),
    waiting: bool = False,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    scope = access.visible_solutions(user)
    if status:
        scope = scope.where(Solution.status == status)
    if team:
        scope = scope.where(Solution.team == team)
    if q and q.strip():
        scope = scope.where(Solution.title.ilike(like_pattern(q.strip())))
    if waiting:  # something is waiting for an approver
        scope = scope.where(
            Solution.id.in_(
                select(SolutionVersion.solution_id).where(
                    SolutionVersion.status == VersionStatus.PENDING
                )
            )
        )
    total = db.scalar(select(func.count()).select_from(scope.subquery()))
    rows = db.scalars(
        scope.options(
            selectinload(Solution.versions).selectinload(SolutionVersion.author),
            selectinload(Solution.versions).selectinload(SolutionVersion.solution),
        )
        .order_by(Solution.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = []
    for s in rows:
        seen = [v for v in s.versions if access.can_see_version(user, v)]
        latest = seen[-1]
        items.append(
            SolutionRow(
                id=s.id, title=latest.title, team=s.team, status=s.status,
                latest_status=latest.status, latest_version_id=latest.id,
                updated_at=latest.submitted_at or latest.created_at,
                author=UserRef.model_validate(latest.author),
            )
        )
    return SolutionPage(items=items, total=total, page=page, page_size=page_size)


@router.post("/solutions", response_model=SolutionOut, status_code=201)
def create_solution(
    body: SolutionCreate,
    request: Request,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    require_writer(db, user, body.team)
    if body.complaint_id:
        complaint = load_visible(db, user, body.complaint_id)  # 404 if not theirs to see
        if not can_manage(user, complaint):
            raise forbidden("Only the support team of that complaint can link it.")
    solution = Solution(
        title=body.title, team=body.team, complaint_id=body.complaint_id, created_by_id=user.id
    )
    db.add(solution)
    db.flush()
    db.add(
        SolutionVersion(
            solution_id=solution.id, number=1, title=body.title, body=body.body,
            status=VersionStatus.DRAFT, author_id=user.id,
        )
    )
    log(db, request, "solution.create", user, solution, version=1)
    db.commit()
    return saved(db, user, solution.id)


@router.get("/solutions/{solution_id}", response_model=SolutionOut)
def get_solution(solution_id: int, user: User = Depends(view), db: Session = Depends(get_db)):
    return solution_out(db, user, load_solution(db, user, solution_id))


@router.post("/solutions/{solution_id}/versions", response_model=SolutionOut, status_code=201)
def new_version(
    solution_id: int,
    request: Request,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    solution = load_solution(db, user, solution_id, lock=True)
    require_writer(db, user, solution.team)
    if solution.status != SolutionStatus.ACTIVE:
        raise ApiError(409, "solution_retired", "This solution is retired. Restore it instead.")
    start_draft(db, request, user, solution, "solution.new_version")
    return saved(db, user, solution.id)


def start_draft(db, request, user, solution, action) -> None:
    if open_version(solution):
        raise ApiError(
            409, "version_open", "A version is already being written or waiting for approval."
        )
    latest = solution.versions[-1]
    db.add(copy_of(latest, user, latest.number + 1))
    log(db, request, action, user, solution, version=latest.number + 1)
    db.commit()


@router.post("/solutions/{solution_id}/restore", response_model=SolutionOut, status_code=201)
def restore(
    solution_id: int,
    request: Request,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    solution = load_solution(db, user, solution_id, lock=True)
    require_writer(db, user, solution.team)
    if solution.status != SolutionStatus.RETIRED:
        raise ApiError(409, "not_retired", "This solution is not retired.")
    # It becomes active again only when the new version is approved.
    start_draft(db, request, user, solution, "solution.restore")
    return saved(db, user, solution.id)


@router.post("/solutions/{solution_id}/retire", response_model=SolutionOut)
def retire(
    solution_id: int,
    body: Retire,
    request: Request,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    solution = load_solution(db, user, solution_id, lock=True)
    if not (has_permission(db, user, "solutions.retire") and solution.team in access.teams_of(user)):
        raise forbidden("You cannot retire this solution.")
    if solution.status != SolutionStatus.ACTIVE:
        raise ApiError(409, "not_active", "This solution is already retired.")
    confirm_password(db, request, user, body.password)
    solution.status = SolutionStatus.RETIRED
    solution.retired_at = datetime.now(UTC)
    solution.retired_by_id = user.id
    solution.retire_reason = body.reason
    log(db, request, "solution.retire", user, solution, reason=body.reason)
    db.commit()
    return saved(db, user, solution.id)


# ---------- versions ----------


def own_draft(version: SolutionVersion, user: User) -> None:
    if version.author_id != user.id:
        raise forbidden("Only the author can change this version.")
    if version.status != VersionStatus.DRAFT:
        raise ApiError(409, "version_frozen", "This version can no longer be changed. Start a new one.")


@router.patch("/versions/{version_id}", response_model=SolutionOut)
def edit_version(
    version_id: int,
    body: VersionUpdate,
    request: Request,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    version = load_version(db, user, version_id, lock=True)
    own_draft(version, user)
    changes = body.model_dump(exclude_unset=True)
    if not changes or any(v is None for v in changes.values()):
        raise ApiError(422, "invalid_input", "Give a title or a text to change.")
    for field, value in changes.items():
        setattr(version, field, value)
    log(db, request, "solution.edit", user, version.solution, version=version.number)
    db.commit()
    return saved(db, user, version.solution_id)


@router.post("/versions/{version_id}/files", response_model=SolutionFileOut, status_code=201)
def add_file(
    version_id: int,
    file: UploadFile,
    request: Request,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    config: Settings = request.app.state.settings
    version = load_version(db, user, version_id, lock=True)
    own_draft(version, user)
    if len(version.files) >= config.max_files_per_complaint:
        raise ApiError(
            409, "too_many_files",
            f"A version can have at most {config.max_files_per_complaint} files.",
        )
    try:
        stored = uploads.save_upload(file, config, uploads.SOLUTION_TYPES, uploads.SOLUTION_LABEL)
    except MalwareFound:
        log(db, request, "solution.file_blocked", user, version.solution)
        db.commit()
        raise
    try:
        attachment = SolutionFile(
            version_id=version.id, original_name=stored.original_name,
            content_type=stored.content_type, size_bytes=stored.size, sha256=stored.sha256,
            stored_name=stored.stored_name, uploaded_by_id=user.id,
        )
        db.add(attachment)
        db.flush()
        log(db, request, "solution.file_add", user, version.solution, file_id=attachment.id)
        db.commit()
    except BaseException:
        db.rollback()
        path = uploads.stored_path(config, stored.stored_name)
        if path:
            path.unlink(missing_ok=True)
        raise
    return SolutionFileOut.model_validate(attachment)


@router.delete("/versions/{version_id}/files/{file_id}", status_code=204)
def remove_file(
    version_id: int,
    file_id: int,
    request: Request,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    version = load_version(db, user, version_id, lock=True)
    own_draft(version, user)
    attachment = next((f for f in version.files if f.id == file_id), None)
    if attachment is None:
        raise not_found("File")
    # Only the link is removed. The stored file stays (an older version may use it).
    db.delete(attachment)
    log(db, request, "solution.file_remove", user, version.solution, file_id=file_id)
    db.commit()
    return Response(status_code=204)


@router.get("/solution-files/{file_id}")
def download_file(
    file_id: int,
    request: Request,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    attachment = db.get(SolutionFile, file_id) if 0 < file_id < 2**31 else None
    if attachment is None:
        raise not_found("File")
    version = load_version(db, user, attachment.version_id)  # same visibility as the version
    path = uploads.stored_path(request.app.state.settings, attachment.stored_name)
    if path is None or not path.is_file():
        raise ApiError(404, "file_missing", "The file is no longer available.")
    log(db, request, "solution.file_download", user, version.solution, file_id=file_id)
    db.commit()
    return FileResponse(
        path, media_type=attachment.content_type, filename=attachment.original_name,
        content_disposition_type="attachment",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )


@router.post("/versions/{version_id}/submit", response_model=SolutionOut)
def submit(
    version_id: int,
    request: Request,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    version = load_version(db, user, version_id, lock=True)
    own_draft(version, user)
    version.status = VersionStatus.PENDING
    version.submitted_at = datetime.now(UTC)
    solution = version.solution
    log(db, request, "solution.submit", user, solution, version=version.number)
    notify(
        db, None, "solution.pending",
        f'"{version.title}" is waiting for your approval.', approvers(db), user,
        solution_id=solution.id,
    )
    db.commit()
    return saved(db, user, solution.id)


@router.post("/versions/{version_id}/withdraw", response_model=SolutionOut)
def withdraw(
    version_id: int,
    request: Request,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    version = load_version(db, user, version_id, lock=True)
    if version.author_id != user.id:
        raise forbidden("Only the author can take a version back.")
    if version.status != VersionStatus.PENDING:
        raise ApiError(409, "not_pending", "This version is not waiting for approval.")
    version.status = VersionStatus.DRAFT
    version.submitted_at = None
    log(db, request, "solution.withdraw", user, version.solution, version=version.number)
    db.commit()
    return saved(db, user, version.solution_id)


def reviewable(db: Session, user: User, version: SolutionVersion) -> None:
    """Checks shared by approve and reject. The database enforces the author rule too."""
    if not has_permission(db, user, "solutions.approve"):
        raise forbidden("Only an approver can do this.")
    if version.status != VersionStatus.PENDING:
        raise ApiError(409, "not_pending", "This version is not waiting for approval.")
    if version.author_id == user.id:
        raise ApiError(403, "own_solution", "You cannot approve or reject your own solution.")


@router.post("/versions/{version_id}/approve", response_model=SolutionOut)
def approve(
    version_id: int,
    body: Approve,
    request: Request,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    version = load_version(db, user, version_id, lock=True)
    reviewable(db, user, version)
    confirm_password(db, request, user, body.password)
    solution = fetch_solution(db, version.solution_id, lock=True)
    for older in solution.versions:
        if older.status == VersionStatus.APPROVED:
            older.status = VersionStatus.SUPERSEDED
    db.flush()  # the old one must step aside before the new one is published
    version.status = VersionStatus.APPROVED
    version.index_state = IndexState.WAITING  # the AI worker reads it for meaning search
    version.index_not_before = None
    version.reviewed_by_id = user.id
    version.reviewed_at = datetime.now(UTC)
    solution.title = version.title
    if solution.status == SolutionStatus.RETIRED:  # restored by this approval
        solution.status = SolutionStatus.ACTIVE
        solution.retired_at = solution.retired_by_id = solution.retire_reason = None
    log(db, request, "solution.approve", user, solution, version=version.number)
    notify(
        db, None, "solution.approved",
        f'"{version.title}" was approved by {user.full_name}.', [version.author], user,
        solution_id=solution.id,
    )
    db.commit()
    return saved(db, user, solution.id)


@router.post("/versions/{version_id}/reject", response_model=SolutionOut)
def reject(
    version_id: int,
    body: Reject,
    request: Request,
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    version = load_version(db, user, version_id, lock=True)
    reviewable(db, user, version)
    version.status = VersionStatus.REJECTED
    version.reviewed_by_id = user.id
    version.reviewed_at = datetime.now(UTC)
    version.reject_reason = body.reason
    log(db, request, "solution.reject", user, version.solution, version=version.number,
        reason=body.reason)
    notify(
        db, None, "solution.rejected",
        f'"{version.title}" was sent back by {user.full_name}: {body.reason[:120]}',
        [version.author], user, solution_id=version.solution_id,
    )
    db.commit()
    return saved(db, user, version.solution_id)


# ---------- approvals and search ----------


@router.get("/approvals", response_model=list[ReviewRow])
def approvals(
    user: User = Depends(require_permission("solutions.approve")), db: Session = Depends(get_db)
):
    """Versions waiting for review, oldest first. Never your own."""
    rows = db.scalars(
        select(SolutionVersion)
        .join(Solution)
        .where(
            SolutionVersion.status == VersionStatus.PENDING,
            SolutionVersion.author_id != user.id,
            Solution.team.in_(access.teams_of(user)),
        )
        .options(selectinload(SolutionVersion.author), selectinload(SolutionVersion.solution))
        .order_by(SolutionVersion.submitted_at, SolutionVersion.id)
    ).all()
    return [
        ReviewRow(
            version_id=v.id, solution_id=v.solution_id, title=v.title, team=v.solution.team,
            number=v.number, author=UserRef.model_validate(v.author), submitted_at=v.submitted_at,
        )
        for v in rows
    ]


def snippet(body: str, terms: list[str]) -> str:
    lowered = body.lower()
    at = min((i for i in (lowered.find(t.lower()) for t in terms) if i >= 0), default=0)
    start = max(0, at - 60)
    text = " ".join(body[start : start + 200].split())
    return ("…" if start else "") + text + ("…" if start + 200 < len(body) else "")


def keyword_versions(db: Session, terms: list[str], teams: Iterable[str]) -> list[SolutionVersion]:
    """Approved versions of active solutions that contain every word, best first."""
    query = (
        select(SolutionVersion)
        .join(Solution)
        .where(
            SolutionVersion.status == VersionStatus.APPROVED,
            Solution.status == SolutionStatus.ACTIVE,
            Solution.team.in_(list(teams)),
        )
        .options(selectinload(SolutionVersion.solution))
    )
    for term in terms:
        pattern = like_pattern(term)
        query = query.where(
            or_(SolutionVersion.title.ilike(pattern), SolutionVersion.body.ilike(pattern))
        )
    found = list(db.scalars(query.limit(200)))
    return sorted(found, key=lambda v: (-keyword_score(v, terms), v.title.lower()))


def keyword_score(version: SolutionVersion, terms: list[str]) -> int:
    return sum(
        (3 if t.lower() in version.title.lower() else 0)
        + (1 if t.lower() in version.body.lower() else 0)
        for t in terms
    )


@router.get("/search", response_model=list[SearchHit])
def search(
    request: Request,
    response: Response,
    q: str = Query(..., min_length=1, max_length=200),
    user: User = Depends(view),
    db: Session = Depends(get_db),
):
    """Keyword (every word in the title or text) plus meaning search (Day 8). Only
    APPROVED versions of ACTIVE solutions are looked at: drafts, pending, rejected, old
    and retired ones never appear. If the AI is away, keyword results still come back
    with the header X-Search-Note: meaning-unavailable."""
    terms = [t[:50] for t in q.split()][:8]
    if not terms:
        raise ApiError(422, "invalid_input", "Type a word to search for.")
    teams = access.teams_of(user)
    hits: dict[int, SearchHit] = {}
    for v in keyword_versions(db, terms, teams):
        hits[v.solution_id] = SearchHit(
            solution_id=v.solution_id, version_id=v.id, title=v.title, team=v.solution.team,
            snippet=snippet(v.body, terms), score=keyword_score(v, terms), match="keyword",
        )
    config: Settings = request.app.state.settings
    if config.ai_enabled:
        try:
            matches = retrieve.find(db, q, teams, config, limit=20)
        except ai_client.AiUnavailable:
            response.headers["X-Search-Note"] = "meaning-unavailable"
            matches = []
        for m in matches:
            if m.similarity < config.ai_search_min_similarity:
                continue
            hit = hits.get(m.solution_id)
            if hit:
                hit.match, hit.similarity = "both", m.similarity
                continue
            text = " ".join(m.text.split("\n", 1)[-1].split())  # without the title line
            hits[m.solution_id] = SearchHit(
                solution_id=m.solution_id, version_id=m.version_id, title=m.title, team=m.team,
                snippet=text[:200] + ("…" if len(text) > 200 else ""), score=0,
                match="meaning", similarity=m.similarity,
            )

    def rank(hit: SearchHit):
        return (-(hit.similarity or 0) - (0.3 if hit.match != "meaning" else 0) - hit.score / 100,
                hit.title.lower())

    return sorted(hits.values(), key=rank)[:20]
