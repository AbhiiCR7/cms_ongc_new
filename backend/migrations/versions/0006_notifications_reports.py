"""notifications, outbox events, report permission"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

REPORT_ROLES = ("hardware_admin", "software_admin", "super_admin")


def upgrade() -> None:
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("type", sa.String(30), nullable=False),
        sa.Column("complaint_id", sa.Integer, nullable=True),
        sa.Column("message", sa.String(300), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_notifications"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_notifications_user_id"),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], name="fk_notifications_complaint_id"),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    # Unread count is asked on every page: a small index on unread rows only.
    op.create_index(
        "ix_notifications_unread", "notifications", ["user_id"],
        postgresql_where=sa.text("read_at IS NULL"),
    )

    op.create_table(
        "outbox_events",
        sa.Column("id", sa.BigInteger, sa.Identity(), nullable=False),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("type", sa.String(30), nullable=False),
        sa.Column("payload", JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_outbox_events"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_outbox_events_user_id"),
    )
    op.create_index("ix_outbox_events_created_at", "outbox_events", ["created_at"])

    op.execute(
        "INSERT INTO permissions (code, description) VALUES "
        "('reports.view', 'Download the Word and Excel complaint reports for the own teams')"
    )
    for role in REPORT_ROLES:
        op.execute(
            f"INSERT INTO role_permissions (role, permission_code) VALUES ('{role}', 'reports.view')"
        )


def downgrade() -> None:
    op.execute("DELETE FROM role_permissions WHERE permission_code = 'reports.view'")
    op.execute("DELETE FROM permissions WHERE code = 'reports.view'")
    op.drop_table("outbox_events")
    op.drop_table("notifications")
