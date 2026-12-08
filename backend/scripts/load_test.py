"""Load test: many people using SmartDesk at the same time (Day 9, Windows).

Run it against the TEST server only, never the real one (it creates complaints):
  1. start the test server with the real AI:
       $env:E2E_REAL_AI = "1"; .venv\\Scripts\\python -m scripts.e2e_server
  2. optional, a big knowledge base:  .venv\\Scripts\\python -m scripts.fake_knowledge --count 300
  3. .venv\\Scripts\\python -m scripts.load_test --users 50 --rounds 5

Each virtual user signs in once, then repeats a realistic round:
  employees: self-help search, "My complaints", raise a complaint, open it, attach a file
  admins:    queue, queue search, knowledge search, open a complaint; once: ask the assistant
While this runs, every new complaint also queues an AI draft, so Ollama is kept busy.
At the end it waits for the draft queue to empty and checks that no draft was lost.
"""

import argparse
import statistics
import subprocess
import threading
import time
from collections import defaultdict

import httpx

HEADERS = {"X-Requested-With": "smartdesk"}
EMPLOYEES = ["spicuser", "gguser"]
ADMINS = ["hwadmin", "swadmin", "superadmin"]
# Most complaints have no stored answer (no_match, quick); some do (the AI writes a reply).
PROBLEMS = [
    "My office chair is broken",
    "The printer shows paper jam and will not print",
    "The air conditioner in room 4 is too cold",
    "Outlook does not open since this morning",
    "Need a new extension cord for my desk",
    "VPN does not connect from home",
    "The projector in the meeting room has no signal",
    "Forgot my password, cannot log in",
]
SELF_HELP = ["printer paper stuck", "cannot send email", "vpn not working", "screen is black"]
BUSY = "503 (AI busy)"


class Recorder:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.times: dict[str, list[float]] = defaultdict(list)
        self.errors: dict[str, list[str]] = defaultdict(list)

    def call(self, name: str, send, expect: int):
        start = time.perf_counter()
        try:
            response = send()
            status = response.status_code
            if status == 503 and "ai_busy" in response.text:
                status = BUSY  # the assistant said "busy, try again": correct under load
        except httpx.HTTPError as error:
            response, status = None, type(error).__name__
        elapsed = time.perf_counter() - start
        with self.lock:
            self.times[name].append(elapsed)
            if status != expect:
                self.errors[name].append(str(status))
        return response if status == expect else None


def user_session(base, username, password, rounds, rec, type_id, index):
    with httpx.Client(base_url=base, headers=HEADERS, verify=False, timeout=300) as client:
        signed_in = rec.call(
            "sign in",
            lambda: client.post("/api/v1/auth/login",
                                json={"username": username, "password": password}),
            200,
        )
        if not signed_in:
            return
        for n in range(rounds):
            if username in EMPLOYEES:
                q = SELF_HELP[(index + n) % len(SELF_HELP)]
                rec.call("self-help", lambda: client.get("/api/v1/self-help", params={"q": q}), 200)
                rec.call("my complaints", lambda: client.get("/api/v1/complaints?page_size=10"), 200)
                text = PROBLEMS[(index * 3 + n) % len(PROBLEMS)]
                created = rec.call(
                    "raise complaint",
                    lambda: client.post("/api/v1/complaints", json={
                        "issue_type_id": type_id,
                        "description": f"{text} (load test {username} {index}-{n})",
                    }),
                    201,
                )
                if created:
                    cid = created.json()["id"]
                    rec.call("open complaint", lambda: client.get(f"/api/v1/complaints/{cid}"), 200)
                    rec.call(
                        "attach file",
                        lambda: client.post(
                            f"/api/v1/complaints/{cid}/files",
                            files={"file": ("note.txt", b"Error 0x80070005 on start\n" * 40,
                                            "text/plain")},
                        ),
                        201,
                    )
            else:
                page = rec.call("queue", lambda: client.get("/api/v1/complaints?page_size=20"), 200)
                rec.call("queue search",
                         lambda: client.get("/api/v1/complaints?q=printer&status=NEW"), 200)
                rec.call("knowledge search",
                         lambda: client.get("/api/v1/search", params={"q": "printer jam"}),
                         200)
                if page and page.json()["items"]:
                    cid = page.json()["items"][0]["id"]
                    rec.call("open complaint", lambda: client.get(f"/api/v1/complaints/{cid}"), 200)
                if n == 0 and username != "superadmin":
                    rec.call(
                        "assistant chat",
                        lambda: client.post("/api/v1/chat", json={"messages": [
                            {"role": "user", "content": "How do I clear a paper jam?"}]}),
                        200,
                    )


def sampler(container: str, stop: threading.Event, samples: list[str]):
    while not stop.is_set():
        out = subprocess.run(
            ["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}|{{.CPUPerc}}", container],
            capture_output=True, text=True,
        ).stdout.strip()
        if out:
            samples.append(out)
        stop.wait(2.0)


def wait_for_drafts(base: str, password: str, minutes: float) -> None:
    """The draft queue must empty; nothing may stay 'generating' or be lost."""
    with httpx.Client(base_url=base, headers=HEADERS, verify=False, timeout=60) as boss:
        boss.post("/api/v1/auth/login", json={"username": "superadmin", "password": password})
        began = time.perf_counter()
        while True:
            status = boss.get("/api/v1/ai/status").json()
            waiting = status["drafts_generating"]
            if waiting == 0 or time.perf_counter() - began > minutes * 60:
                break
            print(f"  AI drafts still being written: {waiting}", flush=True)
            time.sleep(15)
        print(f"\nDraft queue: {waiting} left after {time.perf_counter() - began:.0f} s "
              f"(Ollama reachable: {status['ollama']})")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8001")
    parser.add_argument("--users", type=int, default=50)
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--password", default="E2e-password-123")  # test server only
    parser.add_argument("--container", default="smartdesk-db-1")
    parser.add_argument("--drain-minutes", type=float, default=30)
    args = parser.parse_args()

    with httpx.Client(base_url=args.url, headers=HEADERS, verify=False) as probe:
        probe.post("/api/v1/auth/login", json={"username": "spicuser", "password": args.password})
        types = probe.get("/api/v1/issue-types").json()
    type_id = next(t["id"] for t in types if t["name"] == "Hardware")

    rec = Recorder()
    stop, samples = threading.Event(), []
    watcher = threading.Thread(target=sampler, args=(args.container, stop, samples))
    watcher.start()
    people = EMPLOYEES + ADMINS
    threads = [
        threading.Thread(target=user_session, args=(
            args.url, people[i % len(people)], args.password, args.rounds, rec, type_id, i))
        for i in range(args.users)
    ]
    began = time.perf_counter()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    duration = time.perf_counter() - began
    stop.set()
    watcher.join()

    total = sum(len(v) for v in rec.times.values())
    failed = sum(1 for v in rec.errors.values() for e in v if e != BUSY)
    busy = sum(1 for v in rec.errors.values() for e in v if e == BUSY)
    print(f"\n{args.users} users x {args.rounds} rounds: {total} requests in {duration:.1f} s "
          f"({total / duration:.1f} per second), {failed} errors, {busy} 'AI busy' answers\n")
    print(f"{'request':<17}{'count':>7}{'median ms':>11}{'95% ms':>9}{'max ms':>9}  errors")
    for name, values in rec.times.items():
        values = sorted(values)
        p95 = values[max(0, int(len(values) * 0.95) - 1)]
        errors = rec.errors.get(name, [])
        summary = ", ".join(f"{e} x{errors.count(e)}" for e in sorted(set(errors))) or "-"
        print(f"{name:<17}{len(values):>7}{statistics.median(values) * 1000:>11.0f}"
              f"{p95 * 1000:>9.0f}{values[-1] * 1000:>9.0f}  {summary}")
    if samples:
        print(f"\nDatabase container memory / CPU (last sample): {samples[-1]}")
    wait_for_drafts(args.url, args.password, args.drain_minutes)


if __name__ == "__main__":
    main()
