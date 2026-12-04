"""Day 1 machine check. Run from the backend folder:

    .venv\\Scripts\\python -m scripts.check_setup
"""

import math
import subprocess
import sys
import time

import httpx

from app.config import settings
from app.db import database_is_up, make_engine


def check_database() -> str:
    if not database_is_up(make_engine(settings)):
        raise RuntimeError("not reachable; run: docker compose up -d")
    return "connected"


def check_llm() -> str:
    start = time.perf_counter()
    response = httpx.post(
        f"{settings.ollama_url}/api/generate",
        json={
            "model": settings.llm_model,
            "prompt": "Reply with one short sentence: the PC will not start.",
            "stream": False,
            "options": {"num_predict": 40},
        },
        timeout=180,
        trust_env=False,  # never send local AI traffic through a proxy
    )
    response.raise_for_status()
    if not response.json()["response"].strip():
        raise RuntimeError("empty reply")
    return f"replied in {time.perf_counter() - start:.1f} s"


def embed(texts: list[str]) -> list[list[float]]:
    response = httpx.post(
        f"{settings.ollama_url}/api/embed",
        json={"model": settings.embed_model, "input": texts},
        timeout=180,
        trust_env=False,
    )
    response.raise_for_status()
    return response.json()["embeddings"]


def similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.hypot(*a) * math.hypot(*b))


def check_embeddings() -> str:
    start = time.perf_counter()
    problem, same, other = embed(
        [
            "My desktop computer is not starting.",
            "The PC will not switch on.",
            "How do I apply for annual leave?",
        ]
    )
    seconds = time.perf_counter() - start
    close, far = similarity(problem, same), similarity(problem, other)
    if len(problem) != 1024 or close <= far:
        raise RuntimeError(f"unexpected result: size {len(problem)}, {close:.2f} vs {far:.2f}")
    return f"1024 numbers; same meaning {close:.2f}, unrelated {far:.2f}; {seconds:.1f} s"


def check_ocr() -> str:
    output = subprocess.run(
        [settings.tesseract_cmd, "--list-langs"], capture_output=True, text=True, check=True
    ).stdout.split()
    missing = {"eng", "hin"} - set(output)
    if missing:
        raise RuntimeError(f"missing languages: {', '.join(sorted(missing))}")
    return "English and Hindi available"


def main() -> int:
    failed = 0
    for name, check in (
        ("Database", check_database),
        ("Llama reply", check_llm),
        ("Embeddings", check_embeddings),
        ("Tesseract OCR", check_ocr),
    ):
        try:
            print(f"PASS  {name}: {check()}")
        except Exception as error:  # report every check, do not stop at the first
            failed += 1
            print(f"FAIL  {name}: {error}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
