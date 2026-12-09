# SmartDesk AI

Offline AI complaint management system (pilot). Start with `docs/PROGRESS.md`.

## Release 1.0 (office Windows PC, no internet)
Branch `release/1.0`. Install: `docs/INSTALL_WINDOWS.md`. Running it: `docs/HANDOVER.md`.
Acceptance check on the real PC: `docs/UAT_CHECKLIST.md`. What is in it: `docs/RELEASE_NOTES_1.0.0.md`.
The rest of this page is the developer set-up.

## Branches
| Branch | Use |
|---|---|
| `main` | Shared, working version |
| `dev-backend` | Developer A |
| `dev-frontend` | Developer B |

## First-time setup (PowerShell)
Needs: Git, uv, Docker Desktop, Ollama, Tesseract (English + Hindi).

1. Copy `.env.example` to `.env` and set your own database password.
2. `docker compose up -d --wait`
3. `cd backend`
4. `uv venv --python 3.13 .venv`
5. `uv pip install --python .venv\Scripts\python.exe -r requirements.lock.txt`
6. `.venv\Scripts\python -m alembic upgrade head`, set `SEED_PASSWORD` in `.env`,
   then `.venv\Scripts\python -m scripts.seed` and `.venv\Scripts\python -m pytest`
7. `.venv\Scripts\python -m scripts.check_setup`
8. `.venv\Scripts\python -m uvicorn app.main:app --reload`
9. Open http://127.0.0.1:8000/api/v1/health

## Frontend (second window)
1. `cd frontend`
2. `npm ci` and `npx playwright install chromium` (first time)
3. `npm run dev`, then open http://localhost:5173
4. Browser tests: `npm run e2e`; the same in the release set-up (HTTPS, one address): `npm run e2e:release`

Needs Node 22.22 or newer.

Models: `ollama pull llama3.1:8b` and `ollama pull bge-m3`.

Steps 3 to 9 apply to branches that contain the `backend` folder.
