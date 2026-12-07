"""solutions, versions, files, contacts, notification link, permissions"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

VERSION_STATUSES = "'draft', 'pending', 'approved', 'rejected', 'superseded'"
NEW_PERMISSIONS = [
    ("solutions.view", "See solutions of the own teams (approvers: both teams)",
     ["hardware_admin", "software_admin", "super_admin", "approver"]),
    ("solutions.retire", "Retire a solution so it is no longer searchable",
     ["hardware_admin", "software_admin", "super_admin"]),
    ("contacts.manage", "Edit the Contact Us list", ["super_admin"]),
]


def now():
    return sa.func.now()


def upgrade() -> None:
    op.create_table(
        "solutions",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("team", sa.String(10), nullable=False),
        sa.Column("status", sa.String(10), server_default="active", nullable=False),
        sa.Column("complaint_id", sa.Integer, nullable=True),
        sa.Column("created_by_id", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now(), nullable=False),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retired_by_id", sa.Integer, nullable=True),
        sa.Column("retire_reason", sa.Text, nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_solutions"),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], name="fk_solutions_complaint_id"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], name="fk_solutions_created_by_id"),
        sa.ForeignKeyConstraint(["retired_by_id"], ["users.id"], name="fk_solutions_retired_by_id"),
        sa.CheckConstraint("team IN ('hardware', 'software')", name=op.f("ck_solutions_team")),
        sa.CheckConstraint("status IN ('active', 'retired')", name=op.f("ck_solutions_status")),
    )
    op.create_index("ix_solutions_team", "solutions", ["team"])

    op.create_table(
        "solution_versions",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("solution_id", sa.Integer, nullable=False),
        sa.Column("number", sa.Integer, nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("status", sa.String(12), server_default="draft", nullable=False),
        sa.Column("author_id", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by_id", sa.Integer, nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reject_reason", sa.Text, nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_solution_versions"),
        sa.ForeignKeyConstraint(["solution_id"], ["solutions.id"], name="fk_solution_versions_solution_id"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], name="fk_solution_versions_author_id"),
        sa.ForeignKeyConstraint(["reviewed_by_id"], ["users.id"], name="fk_solution_versions_reviewed_by_id"),
        sa.UniqueConstraint("solution_id", "number", name="uq_solution_versions_number"),
        sa.CheckConstraint(f"status IN ({VERSION_STATUSES})", name=op.f("ck_solution_versions_status")),
        sa.CheckConstraint(
            "length(btrim(title)) > 0 AND length(btrim(body)) > 0",
            name=op.f("ck_solution_versions_content"),
        ),
        sa.CheckConstraint(
            "reviewed_by_id IS NULL OR reviewed_by_id <> author_id",
            name=op.f("ck_solution_versions_reviewer"),
        ),
    )
    op.create_index("ix_solution_versions_solution_id", "solution_versions", ["solution_id"])
    op.create_index(
        "uq_solution_versions_open", "solution_versions", ["solution_id"], unique=True,
        postgresql_where=sa.text("status IN ('draft', 'pending')"),
    )
    op.create_index(
        "uq_solution_versions_approved", "solution_versions", ["solution_id"], unique=True,
        postgresql_where=sa.text("status = 'approved'"),
    )

    op.create_table(
        "solution_files",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("version_id", sa.Integer, nullable=False),
        sa.Column("original_name", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.BigInteger, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("stored_name", sa.String(80), nullable=False),
        sa.Column("uploaded_by_id", sa.Integer, nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_solution_files"),
        sa.ForeignKeyConstraint(["version_id"], ["solution_versions.id"], name="fk_solution_files_version_id"),
        sa.ForeignKeyConstraint(["uploaded_by_id"], ["users.id"], name="fk_solution_files_uploaded_by_id"),
        sa.CheckConstraint("size_bytes > 0", name=op.f("ck_solution_files_size")),
    )
    op.create_index("ix_solution_files_version_id", "solution_files", ["version_id"])

    op.create_table(
        "contacts",
        sa.Column("id", sa.Integer, sa.Identity(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("position", sa.String(100), nullable=True),
        sa.Column("email", sa.String(120), nullable=True),
        sa.Column("phone", sa.String(40), nullable=True),
        sa.Column("sort_order", sa.Integer, server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_contacts"),
    )

    op.add_column("notifications", sa.Column("solution_id", sa.Integer, nullable=True))
    op.create_foreign_key(
        "fk_notifications_solution_id", "notifications", "solutions", ["solution_id"], ["id"]
    )

    for code, description, roles in NEW_PERMISSIONS:
        op.execute(f"INSERT INTO permissions (code, description) VALUES ('{code}', '{description}')")
        for role in roles:
            op.execute(
                f"INSERT INTO role_permissions (role, permission_code) VALUES ('{role}', '{code}')"
            )


def downgrade() -> None:
    for code, _, _ in NEW_PERMISSIONS:
        op.execute(f"DELETE FROM role_permissions WHERE permission_code = '{code}'")
        op.execute(f"DELETE FROM permissions WHERE code = '{code}'")
    op.drop_constraint("fk_notifications_solution_id", "notifications", type_="foreignkey")
    op.drop_column("notifications", "solution_id")
    op.drop_table("contacts")
    op.drop_table("solution_files")
    op.drop_table("solution_versions")
    op.drop_table("solutions")
