"""Notifications:

GET  /api/v1/notifications            own list, newest first, plus the unread count
POST /api/v1/notifications/{id}/read  mark one as read (own only)
POST /api/v1/notifications/read-all   mark all own as read
WS   /api/v1/ws                       live events for the signed-in person
"""

import asyncio
import time
from datetime import UTC, datetime
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Query, Response, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.auth.deps import current_user
from app.auth.sessions import COOKIE_NAME, user_for_token
from app.db import get_db
from app.errors import ApiError
from app.models import Notification, User
from app.schemas import NotificationList

router = APIRouter(prefix="/api/v1", tags=["notifications"])

RECHECK_SECONDS = 60  # how often an open connection checks the session is still valid


@router.get("/notifications", response_model=NotificationList)
def list_notifications(
    unread_only: bool = False,
    limit: int = Query(30, ge=1, le=100),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    query = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        query = query.where(Notification.read_at.is_(None))
    items = db.scalars(query.order_by(Notification.id.desc()).limit(limit)).all()
    unread = db.scalar(
        select(func.count()).where(Notification.user_id == user.id, Notification.read_at.is_(None))
    )
    return NotificationList(items=items, unread=unread)


@router.post("/notifications/read-all", status_code=204)
def read_all(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    db.commit()
    return Response(status_code=204)


@router.post("/notifications/{notification_id}/read", status_code=204)
def read_one(notification_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    note = db.get(Notification, notification_id) if 0 < notification_id < 2**31 else None
    # Someone else's notification looks exactly like a missing one.
    if note is None or note.user_id != user.id:
        raise ApiError(404, "not_found", "Notification not found.")
    if note.read_at is None:
        note.read_at = datetime.now(UTC)
        db.commit()
    return Response(status_code=204)


def same_site(socket: WebSocket) -> bool:
    """Browsers always send Origin with a WebSocket. Another website could try to
    open our socket with the user's cookie, so the page must come from this server."""
    origin = socket.headers.get("origin")
    host = socket.headers.get("host", "")
    if not origin:
        return False
    return urlsplit(origin).hostname == urlsplit(f"//{host}").hostname


def signed_in_user_id(socket: WebSocket) -> int | None:
    token = socket.cookies.get(COOKIE_NAME)
    if not token:
        return None
    app = socket.app
    with Session(app.state.engine) as db:
        user = user_for_token(db, token, app.state.settings, touch=False)
        return user.id if user else None


@router.websocket("/ws")
async def live_events(socket: WebSocket):
    # Refused before the connection opens: the browser sees a failed handshake.
    if not same_site(socket):
        await socket.close(code=4403)
        return
    user_id = await run_in_threadpool(signed_in_user_id, socket)
    if user_id is None:
        await socket.close(code=4401)
        return
    await socket.accept()
    hub = socket.app.state.hub
    hub.add(user_id, socket)
    checked = time.monotonic()
    try:
        while True:
            try:
                # The browser sends nothing; this only notices when it goes away.
                message = await asyncio.wait_for(socket.receive(), timeout=RECHECK_SECONDS)
                if message["type"] == "websocket.disconnect":
                    return
            except TimeoutError:
                pass
            if time.monotonic() - checked < RECHECK_SECONDS:
                continue  # messages from the browser are ignored, never acted on
            checked = time.monotonic()
            # Signed out, expired or deactivated: close the connection too.
            if await run_in_threadpool(signed_in_user_id, socket) != user_id:
                await socket.close(code=4401)
                return
    except WebSocketDisconnect:
        pass
    finally:
        hub.remove(user_id, socket)
