"""Database tables as Python classes. Change them only together with a migration."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    UniqueConstraint,
    DateTime,
    ForeignKey,
    false,
    Identity,
    Index,
    MetaData,
    String,
    Text,
    func,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Role(StrEnum):
    EMPLOYEE = "employee"
    HARDWARE_ADMIN = "hardware_admin"
    SOFTWARE_ADMIN = "software_admin"
    APPROVER = "approver"
    SUPER_ADMIN = "super_admin"


class Team(StrEnum):
    HARDWARE = "hardware"
    SOFTWARE = "software"
    UNCERTAIN = "uncertain"


class Status(StrEnum):
    NEW = "NEW"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    WAITING_FOR_EMPLOYEE = "WAITING_FOR_EMPLOYEE"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"  # a drafted resolution awaits an approver
    ESCALATED = "ESCALATED"  # handed up because the team cannot or may not decide
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"
    REOPENED = "REOPENED"


class SolutionStatus(StrEnum):
    ACTIVE = "active"
    RETIRED = "retired"  # hidden and never searchable until a new version is approved


class VersionStatus(StrEnum):
    DRAFT = "draft"  # being written; only the author sees it
    PENDING = "pending"  # waiting for an approver; frozen
    APPROVED = "approved"  # the current published version
    REJECTED = "rejected"  # sent back with a reason
    SUPERSEDED = "superseded"  # an older approved version, replaced by a newer one


class Priority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


def one_of(column: str, values: type[StrEnum]) -> str:
    allowed = ", ".join(f"'{v.value}'" for v in values)
    return f"{column} IN ({allowed})"


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )


def timestamp(**kwargs) -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), **kwargs)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(one_of("role", Role), name="role"),)

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    full_name: Mapped[str] = mapped_column(String(100))
    department: Mapped[str | None] = mapped_column(String(50))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    # Users are deactivated, never deleted, so old complaints keep their names.
    active: Mapped[bool] = mapped_column(server_default=true())
    created_at: Mapped[datetime] = timestamp()


class UserSession(Base):
    __tablename__ = "sessions"

    # Only a hash of the cookie value is stored.
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = timestamp()
    last_seen_at: Mapped[datetime] = timestamp()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    at: Mapped[datetime] = timestamp(index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    actor_username: Mapped[str | None] = mapped_column(String(50), index=True)
    action: Mapped[str] = mapped_column(String(50))
    target_type: Mapped[str | None] = mapped_column(String(30))
    target_id: Mapped[int | None]
    detail: Mapped[dict | None] = mapped_column(JSONB)
    ip: Mapped[str | None] = mapped_column(String(45))


class IssueType(Base):
    __tablename__ = "issue_types"
    __table_args__ = (CheckConstraint(one_of("team", Team), name="team"),)

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    team: Mapped[str] = mapped_column(String(10))
    active: Mapped[bool] = mapped_column(server_default=true())


class Complaint(Base):
    __tablename__ = "complaints"
    __table_args__ = (
        CheckConstraint(one_of("team", Team), name="team"),
        CheckConstraint(one_of("status", Status), name="status"),
        CheckConstraint(one_of("priority", Priority), name="priority"),
        CheckConstraint("length(btrim(description)) > 0", name="description"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)  # Issue_ID
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)  # User
    issue_type_id: Mapped[int] = mapped_column(ForeignKey("issue_types.id"))  # Issue_Type
    team: Mapped[str] = mapped_column(String(10), index=True)
    description: Mapped[str] = mapped_column(Text)  # Complaint_Description
    status: Mapped[str] = mapped_column(
        String(25), server_default=Status.NEW.value, index=True
    )
    priority: Mapped[str] = mapped_column(String(10), server_default=Priority.MEDIUM.value)
    reported_on: Mapped[datetime] = timestamp(index=True)  # Reported_on
    updated_at: Mapped[datetime] = timestamp(onupdate=func.now())
    resolved_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    remark: Mapped[str | None] = mapped_column(Text)  # Remark (action taken)
    action_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), index=True
    )  # Action_by
    # Goes up by one on every save. A screen that opened an older version cannot
    # overwrite newer changes (the API answers 409 stale_version).
    version: Mapped[int] = mapped_column(server_default="1")

    __mapper_args__ = {"version_id_col": version}

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    issue_type: Mapped[IssueType] = relationship()
    action_by: Mapped[User | None] = relationship(foreign_keys=[action_by_id])
    attachments: Mapped[list["Attachment"]] = relationship(
        back_populates="complaint", order_by="Attachment.id"
    )


class Attachment(Base):
    """A file uploaded for a complaint. The file itself lives in the upload folder."""

    __tablename__ = "attachments"
    __table_args__ = (CheckConstraint("size_bytes > 0", name="size"),)

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id"), index=True)
    original_name: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    # Random name on disk. The name the user chose is never used as a path.
    stored_name: Mapped[str] = mapped_column(String(80), unique=True)
    uploaded_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    uploaded_at: Mapped[datetime] = timestamp()

    complaint: Mapped[Complaint] = relationship(back_populates="attachments")


class Comment(Base):
    """A message on a complaint. Internal notes are for support staff only."""

    __tablename__ = "complaint_comments"
    __table_args__ = (CheckConstraint("length(btrim(text)) > 0", name="text"),)

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(Text)
    internal: Mapped[bool] = mapped_column(server_default=false())
    created_at: Mapped[datetime] = timestamp()

    author: Mapped[User] = relationship()


class HistoryEntry(Base):
    """One change to a complaint: who, when, which field, old and new value."""

    __tablename__ = "complaint_history"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id"), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    at: Mapped[datetime] = timestamp()
    field: Mapped[str] = mapped_column(String(30))
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)

    actor: Mapped[User | None] = relationship()


class Permission(Base):
    """One thing a person may do, such as "users.manage"."""

    __tablename__ = "permissions"

    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    description: Mapped[str] = mapped_column(String(200))


class RolePermission(Base):
    """Which roles hold which permissions. Change the rows, not the code."""

    __tablename__ = "role_permissions"
    __table_args__ = (CheckConstraint(one_of("role", Role), name="role"),)

    role: Mapped[str] = mapped_column(String(20), primary_key=True)
    permission_code: Mapped[str] = mapped_column(
        ForeignKey("permissions.code"), primary_key=True
    )


class SupportTeam(Base):
    __tablename__ = "teams"
    __table_args__ = (CheckConstraint("key IN ('hardware', 'software')", name="key"),)

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    key: Mapped[str] = mapped_column(String(10), unique=True)  # same words as Team
    name: Mapped[str] = mapped_column(String(50))
    active: Mapped[bool] = mapped_column(server_default=true())


class TeamMember(Base):
    __tablename__ = "team_members"

    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    added_at: Mapped[datetime] = timestamp()


class Notification(Base):
    """A message for one person, kept until they read it (and after)."""

    __tablename__ = "notifications"
    # The unread count is asked on every page: a small index on unread rows only.
    __table_args__ = (
        Index("ix_notifications_unread", "user_id", postgresql_where=text("read_at IS NULL")),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)  # recipient
    type: Mapped[str] = mapped_column(String(30))  # for example "complaint.resolved"
    complaint_id: Mapped[int | None] = mapped_column(ForeignKey("complaints.id"))
    solution_id: Mapped[int | None] = mapped_column(ForeignKey("solutions.id"))
    message: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = timestamp()
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OutboxEvent(Base):
    """A live event waiting to be pushed over the WebSocket. Written in the same
    transaction as the change, so an event exists exactly when the change was saved."""

    __tablename__ = "outbox_events"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))  # only this person gets it
    type: Mapped[str] = mapped_column(String(30))
    payload: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = timestamp(index=True)


class Solution(Base):
    """A reusable fix. The words live in its versions; a retired solution is hidden."""

    __tablename__ = "solutions"
    __table_args__ = (
        CheckConstraint("team IN ('hardware', 'software')", name="team"),
        CheckConstraint(one_of("status", SolutionStatus), name="status"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))  # the title of the latest approved version
    team: Mapped[str] = mapped_column(String(10), index=True)
    status: Mapped[str] = mapped_column(String(10), server_default=SolutionStatus.ACTIVE.value)
    complaint_id: Mapped[int | None] = mapped_column(ForeignKey("complaints.id"))  # written from
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = timestamp()
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retired_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    retire_reason: Mapped[str | None] = mapped_column(Text)

    created_by: Mapped[User] = relationship(foreign_keys=[created_by_id])
    versions: Mapped[list["SolutionVersion"]] = relationship(
        back_populates="solution", order_by="SolutionVersion.number"
    )


class SolutionVersion(Base):
    """One wording of a solution. After submit it never changes: an edit is a new version."""

    __tablename__ = "solution_versions"
    __table_args__ = (
        UniqueConstraint("solution_id", "number", name="uq_solution_versions_number"),
        CheckConstraint(one_of("status", VersionStatus), name="status"),
        CheckConstraint("length(btrim(title)) > 0 AND length(btrim(body)) > 0", name="content"),
        # Separation of duties, enforced by the database itself.
        CheckConstraint("reviewed_by_id IS NULL OR reviewed_by_id <> author_id", name="reviewer"),
        # At most one version being written or reviewed, and one published, per solution.
        Index(
            "uq_solution_versions_open", "solution_id", unique=True,
            postgresql_where=text("status IN ('draft', 'pending')"),
        ),
        Index(
            "uq_solution_versions_approved", "solution_id", unique=True,
            postgresql_where=text("status = 'approved'"),
        ),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    solution_id: Mapped[int] = mapped_column(ForeignKey("solutions.id"), index=True)
    number: Mapped[int]
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), server_default=VersionStatus.DRAFT.value)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = timestamp()
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reject_reason: Mapped[str | None] = mapped_column(Text)

    solution: Mapped[Solution] = relationship(back_populates="versions")
    author: Mapped[User] = relationship(foreign_keys=[author_id])
    reviewed_by: Mapped[User | None] = relationship(foreign_keys=[reviewed_by_id])
    files: Mapped[list["SolutionFile"]] = relationship(
        back_populates="version", order_by="SolutionFile.id"
    )


class SolutionFile(Base):
    """A document attached to a version. A new version shares the stored file of the old one."""

    __tablename__ = "solution_files"
    __table_args__ = (CheckConstraint("size_bytes > 0", name="size"),)

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("solution_versions.id"), index=True)
    original_name: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    stored_name: Mapped[str] = mapped_column(String(80))  # not unique: versions share files
    uploaded_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    uploaded_at: Mapped[datetime] = timestamp()

    version: Mapped[SolutionVersion] = relationship(back_populates="files")


class Contact(Base):
    """A line of the Contact Us page. Edited by the super admin."""

    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    position: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(40))
    sort_order: Mapped[int] = mapped_column(server_default="0")
