"""GET /api/v1/issue-types: the list for the "Issue type" drop-down."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import current_user
from app.db import get_db
from app.models import IssueType, User
from app.schemas import IssueTypeOut

router = APIRouter(prefix="/api/v1/issue-types", tags=["issue types"])


@router.get("", response_model=list[IssueTypeOut])
def list_issue_types(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(IssueType).where(IssueType.active).order_by(IssueType.id)).all()
