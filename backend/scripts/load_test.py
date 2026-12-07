"""Load test: many people using SmartDesk at the same time.

Each virtual user signs in once, then repeats a realistic round:
  employees: open "My complaints", raise a complaint, open it, attach a small file
  admins:    open the queue, search it, open a complaint
It reports how long each kind of request took and every error.

Only for a TEST deployment with the fake users (it creates complaints).
  python -m scripts.load_test --url https://localhost:8443 --users 50 --rounds 10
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
        except httpx.HTTPError as error:
            response, status = None, type(error).__name__
        elapsed = time.perf_counter() - start
        with self.lock:
            self.times[name].append(elapsed)
            if status != expect:
                self.errors[name].append(str(status))
        return response if status == expect else None


def user_session(base: str, username: str, password: str, rounds: int, rec: Recorder, type_id: int):
    with httpx.Client(base_url=base, headers=HEADERS, verify=False, timeout=60) as client:
        signed_in = rec.call(
            "sign in",
            lambda: client.post(
                "/api/v1/auth/login", json={"username": username, "password": password}
            ),
            200,
        )
        if not signed_in:
            return
        for n in range(rounds):
            if username in EMPLOYEES:
                rec.call("my complaints", lambda: client.get("/api/v1/complaints?page_size=10"), 200)
                created = rec.call(
                    "raise complaint",
                    lambda: client.post(
                        "/api/v1/complaints",
                        json={
                            "issue_type_id": type_id,
                            "description": f"Load test {username} round {n}: printer offline",
                        },
                    ),
                    201,
                )
                if created:
                    cid = created.json()["id"]
                    rec.call("open complaint", lambda: client.get(f"/api/v1/complaints/{cid}"), 200)
                    rec.call(
                        "attach file",
                        lambda: client.post(
                            f"/api/v1/complaints/{cid}/files",
                            files={"file": ("note.txt", b"Error 0x80070005 on start\n" * 40, "text/plain")},
                        ),
                        201,
                    )
            else:
                page = rec.call("queue", lambda: client.get("/api/v1/complaints?page_size=20"), 200)
                rec.call("queue search", lambda: client.get("/api/v1/complaints?q=printer&status=NEW"), 200)
                if page and page.json()["items"]:
                    cid = page.json()["items"][0]["id"]
                    rec.call("open complaint", lambda: client.get(f"/api/v1/complaints/{cid}"), 200)


def memory_sampler(container: str, stop: threading.Event, samples: list[str]):
    while not stop.is_set():
        out = subprocess.run(
            ["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}|{{.CPUPerc}}", container],
            capture_output=True, text=True,
        ).stdout.strip()
        if out:
            samples.append(out)
        stop.wait(1.0)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="https://localhost:8443")
    parser.add_argument("--users", type=int, default=50)
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--password", default="E2e-password-123")
    parser.add_argument("--container", default="smartdesk-linuxtest-api-1")
    args = parser.parse_args()

    with httpx.Client(base_url=args.url, headers=HEADERS, verify=False) as probe:
        probe.post("/api/v1/auth/login", json={"username": "spicuser", "password": args.password})
        types = probe.get("/api/v1/issue-types").json()
    type_id = next(t["id"] for t in types if t["name"] == "Hardware")

    rec = Recorder()
    stop, samples = threading.Event(), []
    sampler = threading.Thread(target=memory_sampler, args=(args.container, stop, samples))
    sampler.start()
    people = EMPLOYEES + ADMINS
    threads = [
        threading.Thread(
            target=user_session,
            args=(args.url, people[i % len(people)], args.password, args.rounds, rec, type_id),
        )
        for i in range(args.users)
    ]
    began = time.perf_counter()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    duration = time.perf_counter() - began
    stop.set()
    sampler.join()

    total = sum(len(v) for v in rec.times.values())
    failed = sum(len(v) for v in rec.errors.values())
    print(f"\n{args.users} users x {args.rounds} rounds: {total} requests in {duration:.1f} s "
          f"({total / duration:.1f} per second), {failed} errors\n")
    print(f"{'request':<16}{'count':>7}{'median ms':>11}{'95% ms':>9}{'max ms':>9}  errors")
    for name, values in rec.times.items():
        values = sorted(values)
        p95 = values[max(0, int(len(values) * 0.95) - 1)]
        errors = rec.errors.get(name, [])
        summary = ", ".join(f"{e} x{errors.count(e)}" for e in sorted(set(errors))) or "-"
        print(f"{name:<16}{len(values):>7}{statistics.median(values) * 1000:>11.0f}"
              f"{p95 * 1000:>9.0f}{values[-1] * 1000:>9.0f}  {summary}")
    if samples:
        peak = max(samples, key=lambda s: float(s.split("MiB")[0]) if "MiB" in s.split("/")[0]
                   else float(s.split("GiB")[0]) * 1024)
        print(f"\nAPI container peak memory / CPU: {peak}")


if __name__ == "__main__":
    import warnings

    warnings.filterwarnings("ignore")  # the test certificate is self-signed
    main()
