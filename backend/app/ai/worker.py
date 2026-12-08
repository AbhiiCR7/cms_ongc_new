"""Background worker: reads approved solutions and writes complaint drafts.

One thread per server process. It is a daemon thread, so stopping the server never
waits for a slow AI reply. Jobs are claimed in the database (SKIP LOCKED), so
several processes never do the same job twice, and a job left behind by a crashed
process is taken over after its lease runs out.
"""

import logging
import threading

from sqlalchemy.engine import Engine

from app.ai.drafts import draft_next
from app.ai.index import index_next
from app.config import Settings

log = logging.getLogger("smartdesk.ai")


def run_once(engine: Engine, config: Settings) -> bool:
    """Do one job. True if one was done. New knowledge is read before drafts are written."""
    return index_next(engine, config) or draft_next(engine, config)


class Worker:
    def __init__(self, engine: Engine, config: Settings) -> None:
        self.engine, self.config = engine, config
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self.loop, name="ai-worker", daemon=True)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.stopping.set()

    def loop(self) -> None:
        while not self.stopping.is_set():
            try:
                worked = run_once(self.engine, self.config)
            except Exception:  # database away for a moment: try again later
                log.exception("AI worker: will retry")
                worked = False
            if not worked:
                self.stopping.wait(self.config.ai_worker_seconds)
