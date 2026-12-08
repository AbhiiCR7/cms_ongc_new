"""Reads approved solution versions into meaning-search pieces (background job).

When an approver approves a version it is marked index_state="waiting". The worker
(worker.py) picks it up, splits the solution text and every document into pieces,
asks the AI for one meaning vector per piece and saves them. Pieces of the
solution's older versions are removed at the same time.
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, selectinload

from app.ai import ai_client, extract
from app.complaints.uploads import stored_path
from app.config import Settings
from app.models import IndexState, SolutionChunk, SolutionVersion, VersionStatus

log = logging.getLogger("smartdesk.ai")

MAX_PIECES = 80  # per version; keeps one huge manual from blocking the queue
BATCH = 16
LEASE = timedelta(minutes=10)  # a crashed worker's job is taken over after this
RETRY = timedelta(minutes=2)  # Ollama away: try again later

CLAIM = text("""
    UPDATE solution_versions SET index_state = 'working', index_not_before = :lease
    WHERE id = (
        SELECT id FROM solution_versions
        WHERE status = 'approved'
          AND index_state IN ('waiting', 'working')
          AND (index_not_before IS NULL OR index_not_before <= now())
        ORDER BY id LIMIT 1
        FOR UPDATE SKIP LOCKED)
    RETURNING id
""")


def pieces_of(version: SolutionVersion, config: Settings) -> list[tuple[str, str]]:
    """(where it came from, text). Each piece starts with the title for context."""
    sources = [("Solution text", version.body)]
    for document in version.files:
        content = extract.text_of(
            stored_path(config, document.stored_name), document.content_type, config
        )
        if content:
            sources.append((document.original_name, content))
    pieces = []
    for source, content in sources:
        for piece in extract.split(content):
            pieces.append((source, f"{version.title}\n{piece}"))
    return pieces[:MAX_PIECES]


def index_next(engine: Engine, config: Settings) -> bool:
    """Index one waiting version. True if there was one (so look again at once)."""
    with Session(engine) as db:
        version_id = db.scalar(CLAIM, {"lease": datetime.now(UTC) + LEASE})
        db.commit()
        if version_id is None:
            return False
        version = db.scalars(
            select(SolutionVersion)
            .where(SolutionVersion.id == version_id)
            .options(selectinload(SolutionVersion.files))
        ).one()
        try:
            pieces = pieces_of(version, config)
            vectors = []
            for start in range(0, len(pieces), BATCH):
                batch = [p[1] for p in pieces[start : start + BATCH]]
                vectors += ai_client.embed(batch, config, wait_seconds=config.ai_timeout_seconds)
        except ai_client.AiUnavailable:
            version.index_state = IndexState.WAITING
            version.index_not_before = datetime.now(UTC) + RETRY
            version.index_error = "The AI service was not reachable; will try again."
            db.commit()
            return False
        except Exception as error:
            log.exception("indexing version %s failed", version_id)
            version.index_state = IndexState.FAILED
            version.index_error = f"Could not read this version ({type(error).__name__})."[:300]
            db.commit()
            return True

        db.refresh(version, with_for_update=True)
        if version.status != VersionStatus.APPROVED:  # replaced or changed meanwhile
            version.index_state = None
            db.commit()
            return True
        # Pieces of every version of this solution are replaced by this version's.
        older = select(SolutionVersion.id).where(
            SolutionVersion.solution_id == version.solution_id
        )
        db.execute(delete(SolutionChunk).where(SolutionChunk.version_id.in_(older)))
        for number, ((source, content), vector) in enumerate(zip(pieces, vectors), 1):
            db.add(SolutionChunk(
                version_id=version.id, number=number, source=source[:255], text=content,
                embedding=vector,
            ))
        version.index_state = IndexState.DONE
        version.index_not_before = version.index_error = None
        db.commit()
        log.info("indexed version %s: %s pieces", version_id, len(pieces))
        return True
