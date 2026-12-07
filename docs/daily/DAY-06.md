# Day 6: notifications, reports, "Is it fixed?"

Branch `feat/day-06-notifications-reports` on `AbhiiCR7/cms_ongc_new` (never `main`).
Windows only until the owner says to switch to Linux. Solo mode.

## Done
| # | Change | Main files |
|---|---|---|
| 1 | Notifications saved per person, read/unread, "read all" | `backend/app/notifications/`, migration 0006 |
| 2 | Rules: who is told what, inside the same transaction as the change | `notifications/service.py`, `workflow.py`, `manage.py`, `complaints/router.py` |
| 3 | Live push: outbox table, one-second look per process, WebSocket, closes on sign-out | `notifications/live.py`, `notifications/router.py`, `main.py` |
| 4 | Employee answers "Is it fixed?" (Yes closes, No reopens with reason) | `complaints/feedback.py`, `FeedbackPanel.tsx` |
| 5 | Word and Excel reports for SPIC users | `backend/app/reports/`, `pages/Report.tsx` |
| 6 | Bell, toast, announcement for screen readers | `components/NotificationBell.tsx`, `Layout.tsx` |
| 7 | Docs: API v0.6, DECISIONS 13-19, SECURITY, PLAN, PROGRESS | `docs/` |

Database: migration `0006` (applied; downgrade to 0005 and back tested). New package `openpyxl 3.1.5`.

## Tests (Windows)
- Backend **236 passed** (`.venv\Scripts\python -m pytest`, about 3.5 min): 23 notification, 27 report tests.
- Browser **59 passed** (`npm run e2e`, 1.7 min): 7 Day 6 tests, accessibility extended to the Report page, the open bell and the "Is it fixed?" panel in light and dark.
- `npx tsc -b` and `npm run lint` clean.

## Problems found and fixed
1. The bell's always-present announcement area used `role="status"`, which matched the
   page's own success messages and broke two Day 2 tests. Now `aria-live` only.
2. After "Not fixed", the new message appeared only after a reload. Messages now reload when the complaint's version changes.
3. Unread badge contrast was 2.03 in dark mode. Now uses the primary colour pair.
4. A test of mine read the bell before it had loaded (race): now takes the count from the API.

## Not done / not tested
- Edge, Firefox (Chromium only today). Real second computer. Screen reader. Real Word/Excel.
- Several server machines at once; the vite dev server prints "ws proxy ECONNRESET" noise when a tab closes (harmless).
- Report speed with many thousands of rows.

## Next session prompt
"Read docs/PROGRESS.md, docs/PLAN.md, docs/API.md (v0.6), docs/DECISIONS.md. Windows only.
Start Day 7 on a new branch from `feat/day-06-notifications-reports`: solutions and knowledge
(versions, independent approval, retire/restore, document files), Contact Us, About, Docs."
