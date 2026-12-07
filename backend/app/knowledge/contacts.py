"""Contact Us list: anyone signed in reads it, the super admin edits it (Day 7).

GET /api/v1/contacts   POST /api/v1/contacts   PATCH, DELETE /api/v1/contacts/{id}
"""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.auth.deps import current_user, require_permission
from app.db import get_db
from app.errors import ApiError
from app.knowledge.schemas import ContactIn, ContactOut
from app.models import Contact, User

router = APIRouter(prefix="/api/v1/contacts", tags=["contacts"])
manage = require_permission("contacts.manage")


def find(db: Session, contact_id: int) -> Contact:
    contact = db.get(Contact, contact_id) if 0 < contact_id < 2**31 else None
    if contact is None:
        raise ApiError(404, "not_found", "Contact not found.")
    return contact


@router.get("", response_model=list[ContactOut])
def list_contacts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Contact).order_by(Contact.sort_order, Contact.name, Contact.id)).all()


@router.post("", response_model=ContactOut, status_code=201)
def add_contact(
    body: ContactIn, request: Request, user: User = Depends(manage), db: Session = Depends(get_db)
):
    contact = Contact(**body.model_dump())
    db.add(contact)
    db.flush()
    audit.record(db, request, "contact.create", actor=user, target_type="contact", target_id=contact.id)
    db.commit()
    return contact


@router.patch("/{contact_id}", response_model=ContactOut)
def change_contact(
    contact_id: int,
    body: ContactIn,
    request: Request,
    user: User = Depends(manage),
    db: Session = Depends(get_db),
):
    contact = find(db, contact_id)
    for field, value in body.model_dump().items():
        setattr(contact, field, value)
    audit.record(db, request, "contact.update", actor=user, target_type="contact", target_id=contact.id)
    db.commit()
    return contact


@router.delete("/{contact_id}", status_code=204)
def delete_contact(
    contact_id: int,
    request: Request,
    user: User = Depends(manage),
    db: Session = Depends(get_db),
):
    contact = find(db, contact_id)
    db.delete(contact)
    audit.record(db, request, "contact.delete", actor=user, target_type="contact", target_id=contact_id)
    db.commit()
    return Response(status_code=204)
