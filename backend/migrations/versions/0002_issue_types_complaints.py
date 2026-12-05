"""issue types and complaints"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TEAMS = "team IN ('hardware', 'software', 'uncertain')"


def now_column(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    issue_types = op.create_table(
        "issue_types",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("team", sa.String(10), nullable=False),
        sa.Column("active", sa.Boolean, server_default=sa.true(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_issue_types"),
        sa.UniqueConstraint("name", name="uq_issue_types_name"),
        sa.CheckConstraint(TEAMS, name=op.f("ck_issue_types_team")),
    )
    op.bulk_insert(
        issue_types,
        [
            {"name": name, "team": team}
            for name, team in [
                ("Omega", "software"),
                ("Paradigm", "software"),
                ("Geotoma", "software"),
                ("HRS", "software"),
                ("CSSW", "software"),
                ("Hardware", "hardware"),
                ("Other", "uncertain"),
            ]
        ],
    )
    op.create_table(
        "complaints",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("issue_type_id", sa.Integer, nullable=False),
        sa.Column("team", sa.String(10), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("status", sa.String(25), server_default="NEW", nullable=False),
        sa.Column("priority", sa.String(10), server_default="medium", nullable=False),
        now_column("reported_on"),
        now_column("updated_at"),
        sa.Column("resolved_on", sa.DateTime(timezone=True)),
        sa.Column("remark", sa.Text),
        sa.Column("action_by_id", sa.Integer),
        sa.PrimaryKeyConstraint("id", name="pk_complaints"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_complaints_user_id"),
        sa.ForeignKeyConstraint(
            ["issue_type_id"], ["issue_types.id"], name="fk_complaints_issue_type_id"
        ),
        sa.ForeignKeyConstraint(["action_by_id"], ["users.id"], name="fk_complaints_action_by_id"),
        sa.CheckConstraint(TEAMS, name=op.f("ck_complaints_team")),
        sa.CheckConstraint(
            "status IN ('NEW', 'ASSIGNED', 'IN_PROGRESS', 'WAITING_FOR_EMPLOYEE', "
            "'RESOLVED', 'CLOSED', 'REOPENED')",
            name=op.f("ck_complaints_status"),
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high')", name=op.f("ck_complaints_priority")
        ),
        sa.CheckConstraint("length(btrim(description)) > 0", name=op.f("ck_complaints_description")),
    )
    for column in ("user_id", "team", "status", "reported_on"):
        op.create_index(f"ix_complaints_{column}", "complaints", [column])


def downgrade() -> None:
    op.drop_table("complaints")
    op.drop_table("issue_types")
