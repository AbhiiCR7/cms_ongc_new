import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Complaint, IssueType
from scripts.seed import FAKE_USERS, seed


def test_issue_types_are_ready(signed_in):
    types = signed_in("asha").get("/api/v1/issue-types").json()
    assert [(t["name"], t["team"]) for t in types] == [
        ("Omega", "software"),
        ("Paradigm", "software"),
        ("Geotomo", "software"),
        ("HRS", "software"),
        ("CSSW", "software"),
        ("Hardware", "hardware"),
        ("Other", "uncertain"),
    ]


def new_complaint(db, user, **changes):
    omega = db.scalar(select(IssueType).where(IssueType.name == "Omega"))
    values = dict(
        user_id=user.id, issue_type_id=omega.id, team=omega.team, description="Licence error"
    )
    db.add(Complaint(**{**values, **changes}))
    db.commit()


def test_complaint_gets_id_status_and_date(db, make_user):
    new_complaint(db, make_user("asha"))
    row = db.scalar(select(Complaint))
    assert row.id == 1
    assert row.status == "NEW"
    assert row.priority == "medium"
    assert row.reported_on is not None
    assert row.remark is None and row.action_by_id is None


@pytest.mark.parametrize(
    "bad",
    [{"status": "DONE"}, {"team": "magic"}, {"description": "   "}, {"issue_type_id": 999}],
)
def test_database_rejects_bad_complaints(db, make_user, bad):
    user = make_user("asha")
    with pytest.raises(IntegrityError):
        new_complaint(db, user, **bad)


def test_seed_creates_fake_users_once(db):
    assert len(seed(db, "Seed-password-123")) == len(FAKE_USERS)
    assert seed(db, "Seed-password-123") == []
