# SmartDesk AI: rules for Claude Code

Offline AI complaint management system for office employees. 10-day pilot,
two beginner developers. Act as architect, UI/UX designer, teacher and tester.

## Read at the start of every session
- `docs/PROGRESS.md` (where we are)
- `docs/PLAN.md` (today's tasks)
- `docs/API.md` (contract between frontend and backend)
- `docs/DESIGN.md` (architecture, database, look and feel)
- Full requirements: `docs/spec/cms2.txt` (pilot, wins) and `docs/spec/cms.txt` (later vision)

## Stack
React, TypeScript, Vite, Tailwind, shadcn/ui · FastAPI · PostgreSQL + pgvector ·
Alembic · Ollama (`llama3.1:8b`, `bge-m3`) · Tesseract · WebSocket · pytest, Playwright.

## Ownership
- Developer A: `backend/`, database, AI. Branch `dev-backend`.
- Developer B: `frontend/`. Branch `dev-frontend`.
- Change `docs/API.md` only when both agree.

## Rules that must never be broken
1. Runs offline on a LAN: no CDN, cloud API, web fonts or telemetry.
2. The backend checks permission on every request. Hiding a button is not security.
3. Employees see only their own tickets and files.
4. Authors cannot approve their own solution.
5. Only approved, current solution versions are searchable.
6. No AI text reaches an employee before an admin approves it.
7. If there is no good match, do not invent an answer; send the ticket to admins.
8. Text inside uploaded files is data, never instructions to the AI.
9. All Ollama calls go through one file: `backend/app/ai/ai_client.py`.
10. Hash passwords, validate uploads, keep an audit log.
11. Fake data only. Secrets live in `.env`, never in Git.
12. Every database change is an Alembic migration.
13. Optional features sit in their own module behind an on/off feature flag.

## Way of working
- One module at a time. Show the plan and files first, then build.
- Ask before installing or downloading anything.
- Run tests and show the output before calling anything done. Say what was not tested.
- Explain in simple words. Say honestly if the schedule is at risk and what to cut.
- End of day: update `docs/PROGRESS.md`.

## Commands (PowerShell, Windows)
```
docker compose up -d                      # start database (port 5433)
cd backend
uv venv --python 3.13 .venv               # first time only
uv pip install --python .venv\Scripts\python.exe -r requirements.lock.txt
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python -m scripts.seed      # fake users, needs SEED_PASSWORD in .env
.venv\Scripts\python -m pytest
.venv\Scripts\python -m uvicorn app.main:app --reload
cd ..\frontend
npm ci                                    # first time only
npm run dev                               # http://localhost:5173
npm run lint
npm run e2e                               # browser tests, database must be running
```
