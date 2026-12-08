"""Adds many FAKE approved solutions to the TEST database (load test, Day 9).

  .venv\\Scripts\\python -m scripts.fake_knowledge --count 300

Only for the throwaway database "smartdesk_e2e" made by scripts/e2e_server.py; it refuses
any other database. The running test server's worker then reads them for meaning search.
"""

import argparse
import itertools
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import make_engine
from app.models import IndexState, Solution, SolutionVersion, User, VersionStatus

ALLOWED_DB = "smartdesk_e2e"
DEVICES = ["printer", "scanner", "monitor", "keyboard", "mouse", "laptop", "desk phone",
           "projector", "UPS", "docking station"]
SOFTWARE = ["Outlook", "Teams", "Excel", "VPN client", "SAP", "Paradigm", "Omega",
            "web browser", "antivirus", "PDF reader"]
FAULTS = ["does not start", "is very slow", "shows an error code", "stops after a few minutes",
          "cannot connect to the network", "gives a licence message"]
STEPS = ["Restart it and wait two minutes.", "Check that every cable is firmly connected.",
         "Sign out, then sign in again.", "Install the latest update from the IT portal.",
         "Note the error code and the time it happened.", "Try another power socket.",
         "Clear the temporary files from the settings page."]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=300)
    parser.add_argument("--db", default=ALLOWED_DB)
    args = parser.parse_args()
    if args.db != ALLOWED_DB:
        raise SystemExit(f"Only the test database {ALLOWED_DB} may get fake solutions.")
    engine = make_engine(Settings(postgres_db=args.db))
    combos = itertools.cycle(
        [(d, "hardware") for d in DEVICES] + [(s, "software") for s in SOFTWARE]
    )
    with Session(engine) as db:
        author = db.scalar(select(User).where(User.username == "hwadmin"))
        reviewer = db.scalar(select(User).where(User.username == "approver"))
        now = datetime.now(UTC)
        for n in range(args.count):
            thing, team = next(combos)
            fault = FAULTS[(n // 20) % len(FAULTS)]
            title = f"{thing} {fault} (case {n + 1})"
            steps = [STEPS[(n + k) % len(STEPS)] for k in range(3)]
            body = "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
            solution = Solution(title=title, team=team, created_by_id=author.id)
            db.add(solution)
            db.flush()
            db.add(SolutionVersion(
                solution_id=solution.id, number=1, title=title,
                body=f"When the {thing} {fault}:\n{body}\nIf it still fails, raise a complaint.",
                status=VersionStatus.APPROVED, author_id=author.id, submitted_at=now,
                reviewed_by_id=reviewer.id, reviewed_at=now, index_state=IndexState.WAITING,
            ))
        db.commit()
    print(f"Added {args.count} fake approved solutions; the test server's worker reads them now.")


if __name__ == "__main__":
    main()
