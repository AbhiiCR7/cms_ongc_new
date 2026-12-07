"""statuses, complaint version, permissions, teams, Geotomo spelling"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

OLD = ("NEW", "ASSIGNED", "IN_PROGRESS", "WAITING_FOR_EMPLOYEE", "RESOLVED", "CLOSED", "REOPENED")
NEW = ("NEW", "ASSIGNED", "IN_PROGRESS", "WAITING_FOR_EMPLOYEE", "WAITING_FOR_APPROVAL",
       "ESCALATED", "RESOLVED", "CLOSED", "REOPENED")
ROLES = "role IN ('employee', 'hardware_admin', 'software_admin', 'approver', 'super_admin')"


def allowed(values) -> str:
    return "status IN (" + ", ".join(f"'{v}'" for v in values) + ")"


PERMISSIONS = [
    ("users.manage", "Create users, change roles, reset passwords, deactivate accounts"),
    ("teams.manage", "Choose who belongs to the hardware and software teams"),
    ("complaints.view_all", "See every complaint, whatever its team"),
    ("complaints.handle", "Assign, change and move complaints of the team"),
    ("solutions.draft", "Write and edit solution drafts"),
    ("solutions.approve", "Approve or reject solutions written by someone else"),
    ("audit.view", "Read the audit log"),
]
GRANTS = {
    "super_admin": ["users.manage", "teams.manage", "complaints.view_all", "complaints.handle",
                    "solutions.draft", "audit.view"],
    "hardware_admin": ["complaints.handle", "solutions.draft"],
    "software_admin": ["complaints.handle", "solutions.draft"],
    "approver": ["solutions.approve"],
    "employee": [],
}


def upgrade() -> None:
    op.drop_constraint(op.f("ck_complaints_status"), "complaints", type_="check")
    op.create_check_constraint(op.f("ck_complaints_status"), "complaints", allowed(NEW))
    op.add_column("complaints", sa.Column("version", sa.Integer, server_default="1", nullable=False))

    permissions = op.create_table(
        "permissions",
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("description", sa.String(200), nullable=False),
        sa.PrimaryKeyConstraint("code", name="pk_permissions"),
    )
    grants = op.create_table(
        "role_permissions",
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("permission_code", sa.String(40), nullable=False),
        sa.PrimaryKeyConstraint("role", "permission_code", name="pk_role_permissions"),
        sa.ForeignKeyConstraint(
            ["permission_code"], ["permissions.code"], name="fk_role_permissions_permission_code"
        ),
        sa.CheckConstraint(ROLES, name=op.f("ck_role_permissions_role")),
    )
    op.bulk_insert(permissions, [{"code": c, "description": d} for c, d in PERMISSIONS])
    op.bulk_insert(
        grants,
        [{"role": r, "permission_code": c} for r, codes in GRANTS.items() for c in codes],
    )

    teams = op.create_table(
        "teams",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("key", sa.String(10), nullable=False),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("active", sa.Boolean, server_default=sa.true(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_teams"),
        sa.UniqueConstraint("key", name="uq_teams_key"),
        sa.CheckConstraint("key IN ('hardware', 'software')", name=op.f("ck_teams_key")),
    )
    op.bulk_insert(
        teams,
        [{"key": "hardware", "name": "Hardware team"}, {"key": "software", "name": "Software team"}],
    )
    op.create_table(
        "team_members",
        sa.Column("team_id", sa.Integer, nullable=False),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("team_id", "user_id", name="pk_team_members"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], name="fk_team_members_team_id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_team_members_user_id"),
    )
    op.create_index("ix_team_members_user_id", "team_members", ["user_id"])

    op.execute("UPDATE issue_types SET name = 'Geotomo' WHERE name = 'Geotoma'")


def downgrade() -> None:
    op.execute("UPDATE issue_types SET name = 'Geotoma' WHERE name = 'Geotomo'")
    op.drop_table("team_members")
    op.drop_table("teams")
    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_column("complaints", "version")
    # Complaints already in the new statuses go back to the nearest old one.
    op.execute("UPDATE complaints SET status = 'IN_PROGRESS' "
               "WHERE status IN ('WAITING_FOR_APPROVAL', 'ESCALATED')")
    op.drop_constraint(op.f("ck_complaints_status"), "complaints", type_="check")
    op.create_check_constraint(op.f("ck_complaints_status"), "complaints", allowed(OLD))
