# Progress diary

## Day 1 (Developer A): done
Repository, branches, uv environment, backend skeleton, database. 6 tests passed.
Docker could not start containers on the first day; it worked after the next restart.

## Day 5: done (foundation changes from the new brief), 7 Dec 2026
Controlling brief from now: `MASTER_PROMPT.md` (outside Git). New features added, the rest kept.
Repository moved to `https://github.com/AbhiiCR7/cms_ongc_new.git`; old remote removed
locally (nothing deleted on the old GitHub repo). Branch `feat/day-05-notifications-reports`;
nothing pushed to `main`. Solo mode until the second developer is confirmed.

Built: Argon2id (old hashes upgraded at sign-in), `/api/v1`, request ids, statuses
`WAITING_FOR_APPROVAL` and `ESCALATED` (approval moves system-only), optimistic complaint
versions (409 `stale_version`), permissions table, teams and members, last super admin
guard, "Geotomo". Migration 0005. New package `argon2-cffi` (approved).
Tests: 185 backend, 46 browser, lint clean. Details: `docs/daily/DAY-05.md`,
`docs/reports/`, `docs/Day5_Report.docx`.

Not done: team membership not yet used for access; step-up authentication; notifications
and reports (moved to Day 6). Not tested: Edge/Firefox, HTTPS, offline install, load.

## Day 4: done (backend and frontend), 6 Dec 2026
Backend (`dev-backend`, merged into `dev-frontend`):
- Migration 0004: `complaint_comments`, `complaint_history`, index on `action_by_id`
- Queue filters: status, issue type, team, text (description, name, `#12`), start/end
  date (whole days in India time), only mine
- PATCH complaint (type, team, priority, Action by, remark); status moves only from the
  table in `workflow.py`; RESOLVED needs a remark; CLOSED is read-only
- Messages with internal notes employees never receive; full history; audit on every change
- 161 backend tests passed (57 new)

Frontend:
- Queue page (team admins and super admin), filters kept in the address
- Complaint page: next-step buttons, details form, messages, internal notes, history;
  employees see a banner when the team waits for their reply
- 42 Playwright tests passed (7 new); lint clean; npm audit 0 vulnerabilities
- Report: `docs/Day4_Report.docx`

`docs/API.md` is now v0.4: PATCH uses `action_by_id` (the draft said `action_by`).

Problems met: reply said "not found" after an admin moved a complaint to the other
team (fixed: the saved complaint is returned once); a shell quoting slip in search
escaping (caught by a check); one browser test ticked a box too early (test fixed);
queue table too wide and duplicate "Complaint raised" in history (seen in screenshots, fixed).

Not done or not tested:
- Status words still the default ones (question 5 below)
- No live refresh when another admin changes the same complaint (Day 5 WebSocket)
- Malware scanning; Edge/Firefox; screen readers; HTTPS; offline install

## Day 3: done (backend and frontend)
Backend (`dev-backend`, merged into `dev-frontend`):
- Migration 0003 `attachments`; complaint create, list (newest first, paged), view
- Visibility: owner; hardware admin (hardware + uncertain); software admin (software +
  uncertain); super admin (all). Hidden and missing complaints both answer 404.
- "Other" complaints: team guessed from keywords, "uncertain" when unclear
- Uploads: JPG, PNG, PDF, PPTX, TXT; content must match the extension; 20 MB; 5 files;
  random stored names in `uploads/` (outside the code, ignored by Git); oversized
  requests refused before reading; protected download, always as attachment; audited
- 104 backend tests passed

Frontend:
- Employee home with "Raise an issue" and "My complaints" (existing CMS columns)
- Raise an issue: issue type, description with counter, drag and drop or "Choose
  files", checks before upload, progress per file, partial failure reported
- Complaint page: details, description, remark, files with download, add more files
- Saved dark mode now applies before the first screen appears
- 35 Playwright tests passed (Day 2 + Day 3)
- Report: `docs/Day3_Report.docx`

Problems met: one browser test run stalled on its first action and one test-server
start timed out; both passed on retry and could not be reproduced. Two test mistakes
fixed (shared upload folder between tests; text matched twice).

Not done or not tested:
- No malware scanning of uploads (ask IT which scanner is approved)
- Image preview inside the page (files download only)
- Edge/Firefox, screen readers, HTTPS, offline install
- Admins cannot change the team or status yet (Day 4)

## Day 2: done (backend and frontend)
Frontend (built on `dev-frontend`, which now includes `dev-backend`):
- Design A; Vite, React, TypeScript, Tailwind, React Router; shadcn-style components
- Login, sidebar layout, role guards, super admin user management, profile, light/dark
- 20 Playwright tests passed (own database `smartdesk_e2e`); 53 backend tests passed
- Not tested: Edge/Firefox, screen readers, HTTPS, offline machine install
- Report: `docs/Day2_Report.docx`

### Backend details
- Migrations 0001 (users, sessions, audit_log) and 0002 (issue_types, complaints)
- Login, logout, me; 5 roles; login limit; user management; issue type list
- Fake users seeded in the local database
- 53 tests passed (42 s; one earlier run took 7 minutes, cause unknown, not repeated)
- Checked on a running server: all fake users sign in; only superadmin reaches /api/users

### Installed after Day 2 (ready for later days)
- `python-multipart` (uploads, Day 3), `python-docx` (report, Day 5), `bge-m3` (search, Day 7)
- Machine check: all 4 pass (database, Llama 11.0 s, embeddings 0.85 same vs 0.44
  unrelated, Tesseract). 53 tests passed after the installs.
- Day 3 NOT started, on request.

### Developer B must know
`docs/API.md` v0.2: "tickets" are now "complaints", fields follow the existing system,
users have a department. Please review and agree.

### Not done
- Merge `dev-frontend` into `main` (after both developers agree)

### Open questions
1. Is the spelling "Geotoma" or "Geotomo"? What does CSSW stand for?
2. Chat assistant: may it show an approved solution word for word at once, while any
   newly written AI text still waits for admin approval? (Assumed until answered: yes,
   but not built before this is confirmed.)
3. Report: all users or SPIC only? (Assumed: optional department filter.)
4. Must old complaints from the existing system be imported?
5. What status words does the existing system use?

### Schedule risk
Report and chat assistant were added to the 10 days. If late, drop suggestions while
typing and the dashboard first.

## First task next session
Day 6 (new branch from `feat/day-05-notifications-reports`): notifications (table,
outbox, worker, WebSocket, bell), Word and Excel reports with start and end date,
employee confirms fixed or reopens with a reason. Needs answer: report scope (DECISIONS #3).
