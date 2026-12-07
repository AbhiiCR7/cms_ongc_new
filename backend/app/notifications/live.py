"""Live delivery over the WebSocket.

Every server process keeps its own open connections (user id -> sockets) and
looks for new outbox events once a second. Each process reads ALL new events
and passes on only those for people connected to it, so this also works with
several processes (WEB_WORKERS) without any extra software.

Events are read again for 60 seconds (a transaction that started earlier may be
saved later) and skipped when already sent. If a browser misses an event (it was
offline), it fetches GET /notifications when it reconnects: the database list is
the truth, the live push is only a shortcut.
"""

import asyncio
import logging
import time
from collections import defaultdict
from datetime import datetime

from fastapi import WebSocket
from sqlalchemy import delete, func, select, text
from sqlalchemy.engine import Engine

from app.models import OutboxEvent

log = logging.getLogger("smartdesk.live")
REREAD = text("interval '60 seconds'")
KEEP = text("interval '7 days'")


class Hub:
    def __init__(self) -> None:
        self.sockets: dict[int, set[WebSocket]] = defaultdict(set)
        self.sent: dict[int, float] = {}  # event id -> when sent (monotonic)
        self.since: datetime | None = None  # events before the process started are old

    def add(self, user_id: int, socket: WebSocket) -> None:
        self.sockets[user_id].add(socket)

    def remove(self, user_id: int, socket: WebSocket) -> None:
        self.sockets[user_id].discard(socket)
        if not self.sockets[user_id]:
            del self.sockets[user_id]

    async def send(self, user_id: int, payload: dict) -> None:
        for socket in list(self.sockets.get(user_id, ())):
            try:
                await socket.send_json(payload)
            except Exception:  # closed meanwhile: forget it
                self.remove(user_id, socket)

    def new_events(self, engine: Engine) -> list[OutboxEvent]:
        with engine.connect() as connection:
            if self.since is None:
                self.since = connection.scalar(select(func.now()))
            rows = connection.execute(
                select(OutboxEvent.id, OutboxEvent.user_id, OutboxEvent.payload)
                .where(
                    OutboxEvent.created_at >= self.since,
                    OutboxEvent.created_at >= func.now() - REREAD,
                )
                .order_by(OutboxEvent.id)
                .limit(1000)
            ).all()
        return [row for row in rows if row.id not in self.sent]

    async def deliver(self, engine: Engine) -> int:
        rows = await asyncio.to_thread(self.new_events, engine)
        now = time.monotonic()
        for row in rows:
            self.sent[row.id] = now
            await self.send(row.user_id, row.payload)
        # Forget ids that can no longer come back (older than the reread window).
        for event_id in [i for i, at in self.sent.items() if now - at > 120]:
            del self.sent[event_id]
        return len(rows)


def remove_old_events(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(delete(OutboxEvent).where(OutboxEvent.created_at < func.now() - KEEP))


async def run(hub: Hub, engine: Engine, every: float) -> None:
    """Runs for the life of the process (started in main.py)."""
    last_cleanup = 0.0
    while True:
        try:
            await hub.deliver(engine)
            if time.monotonic() - last_cleanup > 3600:
                await asyncio.to_thread(remove_old_events, engine)
                last_cleanup = time.monotonic()
        except asyncio.CancelledError:
            raise
        except Exception:
            # Database briefly away: try again next round, never stop.
            log.exception("live events: will retry")
        await asyncio.sleep(every)
