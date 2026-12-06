"""complaint comments and history"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def now_column(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.create_index("ix_complaints_action_by_id", "complaints", ["action_by_id"])
    op.create_table(
        "complaint_comments",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("complaint_id", sa.Integer, nullable=False),
        sa.Column("author_id", sa.Integer, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("internal", sa.Boolean, server_default=sa.false(), nullable=False),
        now_column("created_at"),
        sa.PrimaryKeyConstraint("id", name="pk_complaint_comments"),
        sa.ForeignKeyConstraint(
            ["complaint_id"], ["complaints.id"], name="fk_complaint_comments_complaint_id"
        ),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], name="fk_complaint_comments_author_id"),
        sa.CheckConstraint("length(btrim(text)) > 0", name=op.f("ck_complaint_comments_text")),
    )
    op.create_index(
        "ix_complaint_comments_complaint_id", "complaint_comments", ["complaint_id"]
    )
    op.create_table(
        "complaint_history",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("complaint_id", sa.Integer, nullable=False),
        sa.Column("actor_id", sa.Integer),
        now_column("at"),
        sa.Column("field", sa.String(30), nullable=False),
        sa.Column("old_value", sa.Text),
        sa.Column("new_value", sa.Text),
        sa.Column("note", sa.Text),
        sa.PrimaryKeyConstraint("id", name="pk_complaint_history"),
        sa.ForeignKeyConstraint(
            ["complaint_id"], ["complaints.id"], name="fk_complaint_history_complaint_id"
        ),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], name="fk_complaint_history_actor_id"),
    )
    op.create_index("ix_complaint_history_complaint_id", "complaint_history", ["complaint_id"])


def downgrade() -> None:
    op.drop_table("complaint_history")
    op.drop_table("complaint_comments")
    op.drop_index("ix_complaints_action_by_id", table_name="complaints")
