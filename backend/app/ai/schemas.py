"""Shapes of the AI API (Day 8)."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.schemas import DbId, Input, UserRef

ReplyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=1000)]


class DraftSource(BaseModel):
    number: int
    solution_id: int
    version_id: int
    title: str
    team: str
    source: str
    similarity: float
    cited: bool
    can_open: bool = False  # may this person open the solution page?


class DraftOut(BaseModel):
    id: int
    complaint_id: int
    status: str
    text: str | None
    sources: list[DraftSource]
    best_score: float | None
    note: str | None
    model: str | None
    created_at: datetime
    finished_at: datetime | None
    requested_by: UserRef | None
    reviewed_by: UserRef | None
    reviewed_at: datetime | None
    final_text: str | None
    reject_reason: str | None
    can_review: bool = False


class DraftApprove(Input):
    version: DbId  # the complaint version the screen showed
    text: ReplyText  # may be edited by the admin


class DraftReject(Input):
    reason: Reason


class FileRef(BaseModel):
    id: int
    name: str
    content_type: str
    size: int


class AnswerOut(BaseModel):
    """What the employee receives: the approved text and the solutions' documents."""

    text: str
    approved_by: UserRef
    approved_at: datetime
    titles: list[str]
    files: list[FileRef]


class SelfHelpHit(BaseModel):
    solution_id: int
    title: str
    team: str
    body: str  # word for word, as the approver approved it
    similarity: float | None
    files: list[FileRef]


class SelfHelpPage(BaseModel):
    items: list[SelfHelpHit]
    mode: Literal["meaning", "keyword"]  # keyword: the AI was not reachable


class ChatMessage(Input):
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ChatIn(Input):
    messages: Annotated[list[ChatMessage], Field(min_length=1, max_length=12)]


class ChatSource(BaseModel):
    number: int
    solution_id: int
    title: str
    source: str
    similarity: float
    cited: bool


class ChatOut(BaseModel):
    answer: str
    found: bool  # False: no approved solution fits, nothing was invented
    sources: list[ChatSource]


class Features(BaseModel):
    ai: bool
    suggestions: bool
    image_ocr: bool


class AiStatus(BaseModel):
    ollama: bool
    llm_model: str
    embed_model: str
    versions_indexed: int
    versions_waiting: int
    versions_failed: int
    drafts_generating: int
