# SmartDesk 1.0: handover and day-to-day running

For: whoever looks after the pilot PC after the developers. Install first with
`docs/INSTALL_WINDOWS.md`. Simple rule: **SmartDesk runs while the Windows account is
signed in and Docker Desktop is running.**

## What runs
| Part | What it is | How it starts |
|---|---|---|
| Docker Desktop | runs the database (PostgreSQL with pgvector) | at sign-in (Docker setting) |
| Ollama | runs the two AI models on this PC | at sign-in (Ollama default) |
| SmartDesk | website and API on `https://<pc-name>` (port 443) | task "SmartDesk" at sign-in |

Nothing connects to the internet. People in the office open `https://<pc-name>` in Edge or Chrome.

## Daily and weekly jobs
| When | Job | How |
|---|---|---|
| Daily | Backup | `powershell -ExecutionPolicy Bypass -File deploy\backup.ps1` then copy the new `backups\<date>` folder to another machine |
| Weekly | Look at the logs | `logs\*.err.log`: look for `ERROR` |
| Weekly | Disk space | keep 10 GB free (uploads and backups grow) |
| Monthly | Practise a restore | `deploy\restore.ps1 -From backups\<date> -Database smartdesk_restore -UploadsTo restore-check\uploads` (a copy; live data untouched) |

To run the backup daily by itself: Task Scheduler > Create Basic Task > Daily >
Start a program `powershell.exe`, arguments
`-NoProfile -ExecutionPolicy Bypass -File C:\SmartDesk\deploy\backup.ps1`, start in `C:\SmartDesk`.
Back up `.env` once, separately, to a safe place: without it the database password is lost.

## Start, stop, restart
- **Start**: sign in (automatic), or `powershell -ExecutionPolicy Bypass -File deploy\windows\start-smartdesk.ps1`.
- **Stop**: `powershell -ExecutionPolicy Bypass -File deploy\windows\stop-smartdesk.ps1`
  (stops the task and every server process; "End" in Task Scheduler alone can leave worker processes running).
- **Restart**: stop, then start.
- **Is it running?** Open `https://<pc-name>/api/v1/health` → `{"status":"ok"}`;
  `/api/v1/health/db` checks the database too.
- After Windows updates, sign in again: everything starts by itself in about two minutes.

## Users
- The super admin adds, edits and deactivates users on the **Users** page. Users are never
  deleted (their old complaints keep their names).
- Forgotten password: the super admin sets a new one on the Users page.
- Locked out after 5 wrong passwords: wait 15 minutes.
- The last active super admin cannot be removed. If every super admin is lost, a developer must
  add one in the database. `scripts.create_admin` only works while there is none.

## Backup and restore
Backups hold the database (`database.dump`), the uploaded files (`uploads.zip`) and
`SHA256SUMS.txt`. To restore, on the same or a new PC with SmartDesk installed:
```
powershell -ExecutionPolicy Bypass -File deploy\restore.ps1 -From backups\<date> -Force
```
It checks the checksums first and refuses a damaged backup. `-Force` is needed because it
replaces the live data. Stop SmartDesk before a restore and start it afterwards.

## Updating to a new version
1. Make a backup (above) and copy it off the PC.
2. Stop SmartDesk.
3. Copy the new bundle over the old folder (keep `.env`, `uploads\`, `backups\`, `deploy\certs\`).
4. Run `deploy\windows\install.ps1` again: it installs the new packages and updates the
   database tables (Alembic). The start script also updates the tables at every start.
5. Start SmartDesk and check the health address.

## The AI
- Models: `llama3.1:8b` (writes drafts and chat answers) and `bge-m3` (search by meaning).
- If Ollama is not running, SmartDesk still works: searches use keywords only, and drafts
  wait until Ollama is back. Restart Ollama from the Start menu.
- The AI answers only from **approved** solutions. If nothing fits, it says so and the complaint
  goes to the team. Every AI reply to an employee is approved by an admin first.
- To change how strict the matching is: `AI_MIN_SIMILARITY` in `.env` (default 0.58, measured
  on Day 9). Do not lower it below 0.55 without a new evaluation (`backend\scripts\ai_eval.py`).

## Settings that matter (`.env`)
| Setting | Pilot value | Meaning |
|---|---|---|
| `COOKIE_SECURE` | `true` | sign-in cookie only over HTTPS |
| `WEB_DIST` | `frontend/dist` | the backend serves the website |
| `MALWARE_SCAN` | `defender` | every upload is scanned by Windows Defender |
| `ENABLE_API_DOCS` | `false` | the API test page loads files from the internet: keep off |
| `COMPLAINTS_PER_HOUR` | `20` | per person; stops flooding |
| `AI_ENABLED` | `true` | `false` switches every AI feature off |
| `FEATURE_SUGGESTIONS`, `FEATURE_IMAGE_OCR` | `true` | optional features (rule 13) |

After changing `.env`, restart SmartDesk.

## Known limits of version 1.0
See `docs/SECURITY.md` (Known gaps) and `docs/RELEASE_NOTES_1.0.0.md`. The most important:
- One PC: if it is off, SmartDesk is off. There is no second server.
- AI drafts can leave out a step: admins must compare each draft with its sources before approving.
- Tested on Chrome (Chromium) only; Edge uses the same engine. Firefox not tested.
- The test certificate makes browsers warn; use IT's certificate for the pilot.

## Who to ask
Developer contacts and IT contacts go on the **Contact Us** page (super admin edits it).
Code: Git branch `release/1.0`. Rules for future changes: `CLAUDE.md` and `docs/DECISIONS.md`.
