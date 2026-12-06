"""attachments"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "attachments",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("complaint_id", sa.Integer, nullable=False),
        sa.Column("original_name", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.BigInteger, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("stored_name", sa.String(80), nullable=False),
        sa.Column("uploaded_by_id", sa.Integer, nullable=False),
        sa.Column(
            "uploaded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_attachments"),
        sa.UniqueConstraint("stored_name", name="uq_attachments_stored_name"),
        sa.ForeignKeyConstraint(
            ["complaint_id"], ["complaints.id"], name="fk_attachments_complaint_id"
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_id"], ["users.id"], name="fk_attachments_uploaded_by_id"
        ),
        sa.CheckConstraint("size_bytes > 0", name=op.f("ck_attachments_size")),
    )
    op.create_index("ix_attachments_complaint_id", "attachments", ["complaint_id"])


def downgrade() -> None:
    op.drop_table("attachments")
