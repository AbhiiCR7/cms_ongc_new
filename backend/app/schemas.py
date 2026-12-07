"""Shapes of the data going in and out of the API."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models import Priority, Role, Status, Team

Username = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[A-Za-z0-9._-]{3,50}$"),
]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Department = Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)]
NewPassword = Annotated[str, Field(min_length=10, max_length=128)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")  # unknown fields are rejected


class LoginIn(Input):
    username: Annotated[
        str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=50)
    ]
    password: Annotated[str, Field(min_length=1, max_length=128)]


class UserCreate(Input):
    username: Username
    full_name: FullName
    department: Department | None = None
    password: NewPassword
    role: Role


class UserUpdate(Input):
    full_name: FullName | None = None
    department: Department | None = None
    password: NewPassword | None = None
    role: Role | None = None
    active: bool | None = None

    @model_validator(mode="after")
    def no_nulls(self):
        for name in self.model_fields_set - {"department"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be empty")
        return self


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    department: str | None
    role: Role
    active: bool


class UserPage(BaseModel):
    items: list[UserOut]
    total: int
    page: int
    page_size: int


class IssueTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    team: str


class ComplaintCreate(Input):
    issue_type_id: Annotated[int, Field(gt=0, lt=2**31)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class UserRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str


class IssueTypeRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class FileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(validation_alias="original_name")
    content_type: str
    size: int = Field(validation_alias="size_bytes")


class ComplaintOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user: UserRef
    issue_type: IssueTypeRef
    team: str
    description: str
    status: str
    priority: str
    reported_on: datetime
    updated_at: datetime
    resolved_on: datetime | None
    remark: str | None
    action_by: UserRef | None
    files: list[FileOut] = Field(validation_alias="attachments")
    # Filled in for the person asking: may they work on it, and which
    # status moves are open to them right now.
    can_manage: bool = False
    next_statuses: list[Status] = []
    can_confirm: bool = False  # the owner may answer "Is it fixed?"
    version: int = 1  # send it back when changing the complaint


class ComplaintPage(BaseModel):
    items: list[ComplaintOut]
    total: int
    page: int
    page_size: int


Remark = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]
DbId = Annotated[int, Field(gt=0, lt=2**31)]


class ComplaintUpdate(Input):
    version: DbId  # the version the person was looking at
    issue_type_id: DbId | None = None
    team: Team | None = None
    priority: Priority | None = None
    action_by_id: DbId | None = None
    remark: Remark | None = None  # empty text or null clears the remark

    @model_validator(mode="after")
    def no_nulls(self):
        for name in self.model_fields_set - {"remark"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be empty")
        return self


class StatusChange(Input):
    version: DbId
    status: Status
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None


class CommentCreate(Input):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    internal: bool = False


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    author: UserRef
    text: str
    internal: bool
    created_at: datetime


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    at: datetime
    actor: UserRef | None
    field: str
    old_value: str | None
    new_value: str | None
    note: str | None


class TeamOut(BaseModel):
    id: int
    key: Team
    name: str
    members: list[UserRef]


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: str
    complaint_id: int | None
    solution_id: int | None = None
    message: str
    created_at: datetime
    read_at: datetime | None


class NotificationList(BaseModel):
    items: list[NotificationOut]
    unread: int


class Feedback(Input):
    """The employee's answer to "Is it fixed?". No needs a reason."""

    version: DbId
    solved: bool
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None

    @model_validator(mode="after")
    def reason_when_not_solved(self):
        if not self.solved and len(self.reason or "") < 5:
            raise ValueError("Tell the support team what is still wrong (at least 5 characters).")
        return self
