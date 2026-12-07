# Day 5: foundation changes from the new brief

Branch `feat/day-05-notifications-reports` on `AbhiiCR7/cms_ongc_new` (never `main`).
Solo mode: one developer plus the agent.

## Done
| # | Change | Main files |
|---|---|---|
| 1 | Argon2id passwords; old scrypt hashes upgraded at next sign-in | `backend/app/auth/passwords.py`, `provider.py` |
| 2 | All routes under `/api/v1` | every router, `frontend/src/lib/api.ts`, tests |
| 3 | `request_id` in every error and `X-Request-ID` on every response; 500s in the same shape | `backend/app/errors.py`, `main.py` |
| 4 | Statuses `WAITING_FOR_APPROVAL`, `ESCALATED`; approval moves system-only | `backend/app/complaints/workflow.py` |
| 5 | Complaint `version`; stale edits get 409 `stale_version`; screen reloads and explains | `models.py`, `manage.py`, `ManagePanel.tsx` |
| 6 | `permissions`, `role_permissions`, `teams`, `team_members`; `require_permission`; teams API; last super admin guard | `models.py`, `auth/deps.py`, `users/teams.py`, `users/router.py` |
| 7 | "Geotoma" renamed "Geotomo" | migration 0005 |
| 8 | Docs: API v0.5, PLAN, DECISIONS, SECURITY, daily reports, index | `docs/` |

Database: migration `0005_foundation` (applied; `alembic check` clean; downgrade tested by `test_migrations.py`).
New package: `argon2-cffi 25.1.0` (with `argon2-cffi-bindings`, `cffi`, `pycparser`), approved by the owner.

## Tests
- Backend: **185 passed** (`.venv\Scripts\python -m pytest`, 87 s).
- Browser: **46 passed** (`npm run e2e`, Days 2–5, 1.7 min). Lint clean.

## Not done / not tested
- Team membership is stored but does not yet change who sees a complaint (decision 11).
- Step-up authentication, password reset by the user, session list: not built.
- Notifications and reports moved to Day 6.
- Edge/Firefox, HTTPS, offline install, load: not tested.

## Next session prompt
"Read docs/PROGRESS.md, docs/PLAN.md, docs/API.md, docs/DECISIONS.md. Start Day 6 on a
new branch from `feat/day-05-notifications-reports`: notifications (table, outbox,
worker, WebSocket, bell), Word and Excel reports with start/end date, employee confirms
fixed or reopens with a reason. Answer open question 3 (report scope) first."
