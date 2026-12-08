r"""AI evaluation (Day 9): is AI_MIN_SIMILARITY right, and does the AI stay grounded?

Uses the REAL models in Ollama and a throwaway database "smartdesk_eval" (wiped each run).
    .venv\Scripts\python -m scripts.ai_eval              # search only (about 1 minute)
    .venv\Scripts\python -m scripts.ai_eval --drafts     # also let the AI write every reply

14 fake approved solutions, 42 example complaints (English and Hindi): 32 have a right
solution, 10 have none. For every cut-off between 0.50 and 0.70 it counts:
  right   the best match is the right solution and passes the cut-off  (an answer is drafted)
  wrong   the best match passes the cut-off but is NOT the right one    (a wrong answer!)
  missed  a right solution exists, but nothing passes                  (sent to the team)
"""

import argparse
import time
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.ai import ai_client, drafts
from app.ai.index import index_next
from app.ai.retrieve import find
from app.config import Settings
from app.models import (
    Complaint,
    IndexState,
    Role,
    Solution,
    SolutionVersion,
    User,
    VersionStatus,
)

EVAL_DB = "smartdesk_eval"
TEAMS = {"hardware", "software"}

SOLUTIONS = {  # key: (team, title, steps)
    "jam": ("hardware", "Printer paper jam",
            "1. Switch the printer off.\n2. Open the back cover.\n3. Pull the stuck paper out "
            "slowly with both hands.\n4. Close the cover and switch the printer on."),
    "toner": ("hardware", "Printer prints faded or blank pages",
              "1. Print the test page from the printer menu.\n2. If it is faint, shake the "
              "toner cartridge gently.\n3. If still faint, ask the hardware team for new toner."),
    "monitor": ("hardware", "Monitor shows no signal",
                "1. Check that the monitor cable is pushed in at both ends.\n2. Press the input "
                "button on the monitor until it shows HDMI or DisplayPort.\n3. Restart the PC."),
    "keyboard": ("hardware", "Wireless keyboard or mouse does not respond",
                 "1. Replace the batteries.\n2. Pull the USB receiver out and plug it into "
                 "another USB port.\n3. Switch the device off and on."),
    "battery": ("hardware", "Laptop battery does not charge",
                "1. Check that the charger light is on.\n2. Try another wall socket.\n"
                "3. Shut down, unplug, hold the power button 15 seconds, plug in again."),
    "cable": ("hardware", "No network on the desk PC",
              "1. Check that the blue network cable is plugged into the PC and the wall.\n"
              "2. Look for a blinking light next to the network port.\n3. Restart the PC."),
    "outlook": ("software", "Outlook does not open",
                "1. Close Outlook in Task Manager.\n2. Start it with outlook.exe /safe.\n"
                "3. If it opens, turn off add-ins under File > Options > Add-ins."),
    "password": ("software", "Forgotten password or account locked",
                 "1. Wait 15 minutes; a locked account unlocks itself.\n2. Use the self-service "
                 "reset page on the intranet.\n3. Still locked: call the software team."),
    "vpn": ("software", "VPN does not connect from home",
            "1. Check the home internet connection.\n2. Restart the VPN client.\n"
            "3. Sign in again with your office account."),
    "teams_mic": ("software", "Microphone not working in Teams",
                  "1. In Teams open Settings > Devices.\n2. Choose the right microphone.\n"
                  "3. In Windows privacy settings allow apps to use the microphone."),
    "omega": ("software", "Omega licence error at start",
              "1. Open Services.\n2. Restart the Omega Licence service.\n3. Start Omega again."),
    "readonly": ("software", "Excel file opens as read-only",
                 "1. Ask colleagues to close the file.\n2. Delete the hidden ~$ lock file next "
                 "to it.\n3. Open the file again."),
    "share": ("software", "Shared drive is missing",
              "1. Open File Explorer.\n2. Choose Map network drive.\n"
              "3. Type the share path from the IT notice and tick Reconnect at sign-in."),
    "antivirus": ("software", "Antivirus blocks a work file",
                  "1. Do not turn the antivirus off.\n2. Note the file name and the message.\n"
                  "3. Raise a complaint; the software team checks the file."),
}

EXAMPLES = [  # (complaint, key of the right solution or None)
    ("Paper is stuck inside the printer", "jam"),
    ("printer says paper jam in tray 2 and stops", "jam"),
    ("The prints are very light, almost white", "toner"),
    ("printer gives empty pages", "toner"),
    ("My screen says no signal after I came back from lunch", "monitor"),
    ("Monitor stays black but the PC is on", "monitor"),
    ("wireless mouse stopped moving", "keyboard"),
    ("keyboard not typing anything, it is the wireless one", "keyboard"),
    ("Laptop is plugged in but battery stays at 0%", "battery"),
    ("my laptop is not charging", "battery"),
    ("No internet on my desk computer, cable is connected", "cable"),
    ("PC shows network cable unplugged", "cable"),
    ("Outlook will not start, it hangs on the loading screen", "outlook"),
    ("mail program crashes when I open it", "outlook"),
    ("I forgot my password", "password"),
    ("Account is locked after wrong attempts", "password"),
    ("Cannot connect to office network from home with VPN", "vpn"),
    ("vpn keeps failing to connect", "vpn"),
    ("Others cannot hear me in the Teams meeting", "teams_mic"),
    ("teams mic not working", "teams_mic"),
    ("Omega shows licence not found when starting", "omega"),
    ("omega license error", "omega"),
    ("Excel says the file is locked for editing by another user", "readonly"),
    ("spreadsheet opens read only", "readonly"),
    ("The S: drive disappeared from my computer", "share"),
    ("cannot see the shared folder any more", "share"),
    ("Antivirus deleted my project file", "antivirus"),
    ("security software is blocking an excel file I need", "antivirus"),
    ("प्रिंटर में कागज फँस गया है", "jam"),
    ("मेरा पासवर्ड भूल गया, लॉगिन नहीं हो रहा", "password"),
    ("घर से वीपीएन कनेक्ट नहीं हो रहा", "vpn"),
    ("मॉनिटर पर नो सिग्नल आ रहा है", "monitor"),
    ("My office chair is broken", None),
    ("The air conditioner in room 4 is too cold", None),
    ("Water is leaking from the ceiling near my desk", None),
    ("I need a second monitor for my work", None),
    ("How do I apply for leave?", None),
    ("The lift on floor 3 is not working", None),
    ("Please give me access to the SAP finance module", None),
    ("My salary slip for November is missing", None),
    ("Need a parking pass for my new car", None),
    ("कैंटीन में खाना ठंडा है", None),
]


def fresh_database(config: Settings) -> None:
    admin = create_engine(Settings().database_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {EVAL_DB} WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {EVAL_DB}"))
    admin.dispose()
    alembic = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic.attributes["database_url"] = config.database_url
    command.upgrade(alembic, "head")


def load_knowledge(db: Session) -> dict[int, str]:
    author = User(username="author", full_name="Author", password_hash="-", role=Role.HARDWARE_ADMIN)
    reviewer = User(username="reviewer", full_name="Reviewer", password_hash="-", role=Role.APPROVER)
    db.add_all([author, reviewer])
    db.flush()
    keys = {}
    for key, (team, title, body) in SOLUTIONS.items():
        solution = Solution(title=title, team=team, created_by_id=author.id)
        db.add(solution)
        db.flush()
        db.add(SolutionVersion(
            solution_id=solution.id, number=1, title=title, body=body,
            status=VersionStatus.APPROVED, author_id=author.id, reviewed_by_id=reviewer.id,
            index_state=IndexState.WAITING,
        ))
        keys[solution.id] = key
    db.commit()
    return keys


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--drafts", action="store_true", help="also let the AI write replies")
    args = parser.parse_args()
    config = Settings(postgres_db=EVAL_DB, ai_worker=False)
    if not ai_client.is_up(config):
        raise SystemExit("Ollama is not running.")
    fresh_database(config)
    engine = create_engine(config.database_url)
    with Session(engine) as db:
        keys = load_knowledge(db)
    while index_next(engine, config):
        pass

    rows = []
    with Session(engine) as db:
        for question, right in EXAMPLES:
            matches = find(db, question, TEAMS, config, limit=3)
            best = matches[0] if matches else None
            rows.append((question, right, keys.get(best.solution_id) if best else None,
                         best.similarity if best else 0.0))

    print(f"\n{'complaint':<58}{'right':>10}{'best':>11}{'score':>7}")
    for question, right, best, score in rows:
        mark = "" if right is None else (" ok" if best == right else " MISMATCH")
        print(f"{question[:57]:<58}{str(right):>10}{str(best):>11}{score:>7.3f}{mark}")

    answerable = sum(1 for r in rows if r[1])
    print(f"\n{answerable} complaints with a right solution, {len(rows) - answerable} without.")
    print(f"{'cut-off':>8}{'right':>8}{'wrong':>8}{'missed':>8}")
    for step in range(0, 11):
        cut = 0.50 + step * 0.02
        right = sum(1 for _, r, b, s in rows if r and b == r and s >= cut)
        wrong = sum(1 for _, r, b, s in rows if s >= cut and b != r)
        missed = sum(1 for _, r, b, s in rows if r and s < cut)
        flag = "  <- current" if abs(cut - config.ai_min_similarity) < 1e-9 else ""
        print(f"{cut:>8.2f}{right:>8}{wrong:>8}{missed:>8}{flag}")

    if args.drafts:
        print("\nReplies written by the AI (cut-off %.2f):" % config.ai_min_similarity)
        outcome = {"pending": 0, "no_match": 0, "grounded_wrong": 0}
        with Session(engine) as db:
            for question, right, *_ in rows:
                complaint = Complaint(description=question, team="uncertain", attachments=[])
                started = time.perf_counter()
                result = drafts.write(db, complaint, config)
                seconds = time.perf_counter() - started
                cited = [s["solution_id"] for s in result.get("sources", []) if s.get("cited")]
                cited_keys = {keys[c] for c in cited}
                status = result["status"]
                if status == "pending" and right not in cited_keys:
                    outcome["grounded_wrong"] += 1
                outcome[status] = outcome.get(status, 0) + 1
                print(f"- [{status}, {seconds:.0f} s, cites {sorted(cited_keys) or '-'}] {question}")
                if status == "pending":
                    print("    " + (result["text"] or "").replace("\n", "\n    ")[:600])
        print(f"\nDrafts: {outcome}")


if __name__ == "__main__":
    main()
