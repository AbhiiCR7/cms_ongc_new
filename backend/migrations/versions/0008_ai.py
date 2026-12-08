"""meaning search (pgvector), AI drafts"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

from app.models import Vector

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

DRAFT_STATUSES = "'generating', 'pending', 'no_match', 'failed', 'approved', 'rejected', 'replaced'"
INDEX_STATES = "'waiting', 'working', 'done', 'failed'"


def upgrade() -> None:
    # pgvector ships inside the database image (pgvector/pgvector:pg16).
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.add_column("solution_versions", sa.Column("index_state", sa.String(10), nullable=True))
    op.add_column(
        "solution_versions",
        sa.Column("index_not_before", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("solution_versions", sa.Column("index_error", sa.String(300), nullable=True))
    op.create_check_constraint(
        "index_state", "solution_versions",
        f"index_state IS NULL OR index_state IN ({INDEX_STATES})",
    )
    # Solutions approved before today are read by the AI once the server starts.
    op.execute("UPDATE solution_versions SET index_state = 'waiting' WHERE status = 'approved'")

    op.create_table(
        "solution_chunks",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("version_id", sa.Integer, nullable=False),
        sa.Column("number", sa.Integer, nullable=False),
        sa.Column("source", sa.String(255), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("embedding", Vector(1024), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_solution_chunks"),
        sa.ForeignKeyConstraint(
            ["version_id"], ["solution_versions.id"],
            name="fk_solution_chunks_version_id", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_solution_chunks_version_id", "solution_chunks", ["version_id"])

    op.create_table(
        "ai_drafts",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("complaint_id", sa.Integer, nullable=False),
        sa.Column("status", sa.String(12), server_default="generating", nullable=False),
        sa.Column("requested_by_id", sa.Integer, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("attempts", sa.Integer, server_default="0", nullable=False),
        sa.Column("not_before", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("text", sa.Text, nullable=True),
        sa.Column("sources", JSONB, nullable=True),
        sa.Column("best_score", sa.Float, nullable=True),
        sa.Column("model", sa.String(50), nullable=True),
        sa.Column("note", sa.String(300), nullable=True),
        sa.Column("reviewed_by_id", sa.Integer, nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("final_text", sa.Text, nullable=True),
        sa.Column("reject_reason", sa.Text, nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_ai_drafts"),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], name="fk_ai_drafts_complaint_id"),
        sa.ForeignKeyConstraint(["requested_by_id"], ["users.id"], name="fk_ai_drafts_requested_by_id"),
        sa.ForeignKeyConstraint(["reviewed_by_id"], ["users.id"], name="fk_ai_drafts_reviewed_by_id"),
        sa.CheckConstraint(f"status IN ({DRAFT_STATUSES})", name="ck_ai_drafts_status"),
    )
    op.create_index("ix_ai_drafts_complaint_id", "ai_drafts", ["complaint_id"])
    op.create_index(
        "uq_ai_drafts_open", "ai_drafts", ["complaint_id"], unique=True,
        postgresql_where=sa.text("status IN ('generating', 'pending')"),
    )


def downgrade() -> None:
    op.drop_table("ai_drafts")
    op.drop_table("solution_chunks")
    op.drop_constraint("ck_solution_versions_index_state", "solution_versions")
    op.drop_column("solution_versions", "index_error")
    op.drop_column("solution_versions", "index_not_before")
    op.drop_column("solution_versions", "index_state")
    # The vector extension stays: removing it needs more rights and harms nothing.
