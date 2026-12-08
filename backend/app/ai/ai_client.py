"""The ONLY file that talks to Ollama (rule 9). Everything else calls these functions.

    embed(texts)              -> one meaning vector per text (bge-m3, 1024 numbers)
    chat(system, messages)    -> the model's reply (llama3.1:8b)
    is_up()                   -> is Ollama answering?

Ollama runs on this computer (OLLAMA_URL), so nothing leaves the network. Any
failure becomes AiUnavailable, and callers then fall back (keyword search, "the AI
is not reachable") instead of breaking.
"""

import logging
import threading

import httpx

from app.config import Settings
from app.models import EMBED_DIMENSIONS

log = logging.getLogger("smartdesk.ai")


class AiUnavailable(Exception):
    """Ollama is off, too slow, or answered something unexpected."""


class AiBusy(AiUnavailable):
    """Every reply slot is in use (a CPU can write only so many at once)."""


# Same settings on every call: other values would make Ollama reload the model.
OPTIONS = {"temperature": 0.1, "seed": 7, "num_ctx": 4096}

_slots: threading.BoundedSemaphore | None = None
_embed_slots: threading.BoundedSemaphore | None = None
_slots_lock = threading.Lock()


def _reply_slots(config: Settings) -> threading.BoundedSemaphore:
    global _slots
    with _slots_lock:
        if _slots is None:
            _slots = threading.BoundedSemaphore(max(1, config.ai_max_parallel))
        return _slots


def _search_slots(config: Settings) -> threading.BoundedSemaphore:
    """Day 9 load test: while the model writes drafts the CPU is full, and every request
    waiting for a meaning vector held one of the server's worker threads, so even plain
    pages had to queue. Now only a few may wait; the rest fall back to keywords at once."""
    global _embed_slots
    with _slots_lock:
        if _embed_slots is None:
            _embed_slots = threading.BoundedSemaphore(max(1, config.ai_max_parallel_embed))
        return _embed_slots


def _post(config: Settings, path: str, body: dict, timeout: float) -> dict:
    url = config.ollama_url.rstrip("/") + path
    try:
        response = httpx.post(url, json=body, timeout=timeout)
    except httpx.HTTPError as error:
        log.warning("Ollama not reachable: %s", type(error).__name__)
        raise AiUnavailable("not reachable") from None
    if response.status_code != 200:
        log.warning("Ollama answered HTTP %s", response.status_code)
        raise AiUnavailable(f"HTTP {response.status_code}")
    try:
        return response.json()
    except ValueError:
        raise AiUnavailable("not JSON") from None


def embed(texts: list[str], config: Settings, *, wait_seconds: float | None = None) -> list[list[float]]:
    """wait_seconds: how long to wait for a free search slot (default: the setting).
    Busy raises AiBusy, which callers treat like "AI away" (keyword search instead)."""
    if not texts:
        return []
    slots = _search_slots(config)
    wait = config.ai_embed_wait_seconds if wait_seconds is None else wait_seconds
    if not slots.acquire(timeout=wait):
        raise AiBusy("search busy")
    try:
        data = _post(
            config, "/api/embed",
            {"model": config.embed_model, "input": texts, "truncate": True,
             "keep_alive": config.ai_keep_alive},
            timeout=120,
        )
    finally:
        slots.release()
    vectors = data.get("embeddings")
    if (
        not isinstance(vectors, list)
        or len(vectors) != len(texts)
        or any(len(v) != EMBED_DIMENSIONS for v in vectors)
    ):
        raise AiUnavailable("unexpected embedding answer")
    return vectors


def chat(
    system: str,
    messages: list[dict[str, str]],
    config: Settings,
    *,
    max_tokens: int = 450,
    wait_seconds: float | None = None,
) -> str:
    """wait_seconds: how long to wait for a free slot (default: the AI timeout)."""
    slots = _reply_slots(config)
    if not slots.acquire(timeout=config.ai_timeout_seconds if wait_seconds is None else wait_seconds):
        raise AiBusy("busy")
    try:
        data = _post(
            config, "/api/chat",
            {
                "model": config.llm_model,
                "messages": [{"role": "system", "content": system}, *messages],
                "stream": False,
                "keep_alive": config.ai_keep_alive,
                "options": {**OPTIONS, "num_predict": max_tokens},
            },
            timeout=config.ai_timeout_seconds,
        )
    finally:
        slots.release()
    text = (data.get("message") or {}).get("content")
    if not isinstance(text, str):
        raise AiUnavailable("unexpected chat answer")
    return text.strip()


def is_up(config: Settings) -> bool:
    try:
        return httpx.get(config.ollama_url.rstrip("/") + "/api/tags", timeout=3).status_code == 200
    except httpx.HTTPError:
        return False
