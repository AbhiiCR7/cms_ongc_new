"""Shapes of the knowledge API."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas import DbId, Input, UserRef

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=1000)]
Password = Annotated[str, Field(min_length=1, max_length=128)]


class SolutionCreate(Input):
    title: Title
    team: Literal["hardware", "software"]  # solutions have no "uncertain" team
    body: Body
    complaint_id: DbId | None = None  # the complaint it was written from


class VersionUpdate(Input):
    title: Title | None = None
    body: Body | None = None


class Approve(Input):
    password: Password  # step-up: typed again for this action


class Reject(Input):
    reason: Reason


class Retire(Input):
    password: Password
    reason: Reason


class SolutionFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(validation_alias="original_name")
    content_type: str
    size: int = Field(validation_alias="size_bytes")


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: int
    title: str
    body: str
    status: str
    author: UserRef
    created_at: datetime
    submitted_at: datetime | None
    reviewed_by: UserRef | None
    reviewed_at: datetime | None
    reject_reason: str | None
    files: list[SolutionFileOut]
    # Filled in for the person asking, like can_manage on a complaint.
    can_edit: bool = False  # the author, while it is a draft
    can_submit: bool = False
    can_withdraw: bool = False  # the author takes a pending version back
    can_review: bool = False  # an approver who is not the author


class SolutionOut(BaseModel):
    id: int
    title: str
    team: str
    status: str
    complaint_id: int | None
    created_by: UserRef
    created_at: datetime
    retired_at: datetime | None
    retire_reason: str | None
    current_version_id: int | None  # the approved version
    versions: list[VersionOut]
    can_new_version: bool = False
    can_retire: bool = False
    can_restore: bool = False


class SolutionRow(BaseModel):
    id: int
    title: str
    team: str
    status: str
    latest_status: str  # of the newest version this person may see
    latest_version_id: int
    updated_at: datetime
    author: UserRef


class SolutionPage(BaseModel):
    items: list[SolutionRow]
    total: int
    page: int
    page_size: int


class ReviewRow(BaseModel):
    version_id: int
    solution_id: int
    title: str
    team: str
    number: int
    author: UserRef
    submitted_at: datetime | None


class SearchHit(BaseModel):
    solution_id: int
    version_id: int
    title: str
    team: str
    snippet: str
    score: int  # keyword points (title words count 3, text words 1)
    match: Literal["keyword", "meaning", "both"] = "keyword"
    similarity: float | None = None  # meaning match, 0 to 1


class ContactIn(Input):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    position: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None = None
    sort_order: Annotated[int, Field(ge=0, le=10000)] = 0


class ContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    position: str | None
    email: str | None
    phone: str | None
    sort_order: int
