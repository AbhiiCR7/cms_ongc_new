"""Meaning search: which approved solutions are closest to a question?

Rule 5 is checked HERE, in the query, every time: only pieces of the APPROVED version
of an ACTIVE solution are looked at, so drafts, pending, sent-back, older and retired
versions can never be found, even if their pieces were not cleaned up yet.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import Float, select
from sqlalchemy.orm import Session

from app.ai import ai_client
from app.config import Settings
from app.models import (
    Solution,
    SolutionChunk,
    SolutionStatus,
    SolutionVersion,
    VersionStatus,
)

MAX_QUESTION = 2000


@dataclass
class Match:
    solution_id: int
    version_id: int
    title: str
    team: str
    source: str  # "Solution text" or a document name
    text: str  # the closest piece
    similarity: float  # 0 (unrelated) to 1 (same meaning)


def find(
    db: Session, question: str, teams: Iterable[str], config: Settings, *, limit: int = 5,
    wait_seconds: float | None = None,
) -> list[Match]:
    """Best piece per solution, closest first. Raises AiUnavailable (AiBusy when every
    search slot stays taken for wait_seconds; background jobs pass a long wait)."""
    vector = ai_client.embed([question[:MAX_QUESTION]], config, wait_seconds=wait_seconds)[0]
    distance = SolutionChunk.embedding.op("<=>", return_type=Float)(vector)
    rows = db.execute(
        select(SolutionChunk, SolutionVersion, Solution, (1 - distance).label("similarity"))
        .join(SolutionVersion, SolutionVersion.id == SolutionChunk.version_id)
        .join(Solution, Solution.id == SolutionVersion.solution_id)
        .where(
            SolutionVersion.status == VersionStatus.APPROVED,
            Solution.status == SolutionStatus.ACTIVE,
            Solution.team.in_(list(teams)),
        )
        .order_by(distance)
        .limit(limit * 8)
    ).all()
    best: dict[int, Match] = {}
    seen: set[tuple[str, str]] = set()  # the same text filed for both teams counts once
    for chunk, version, solution, similarity in rows:
        if solution.id not in best and (version.title, chunk.text) not in seen:
            seen.add((version.title, chunk.text))
            best[solution.id] = Match(
                solution.id, version.id, version.title, solution.team, chunk.source,
                chunk.text, round(float(similarity), 4),
            )
    return list(best.values())[:limit]
