# Progress diary

## Day 10: done (release 1.0), 9 Dec 2026, Windows only
Branch `release/1.0`, pushed; not merged to `main`, no tag (owner's instruction). Details and test
evidence: `docs/daily/DAY-10.md`.
- One HTTPS address: the backend serves the built website with the security headers (`WEB_DIST`).
- Offline Windows install: bundle (code, website, 49 wheels, database image, optional models,
  checksums), `install.ps1`, start at sign-in, stop, test certificate. Trial install from the
  bundle into a separate folder worked end to end.
- First super admin: `scripts.create_admin`.
- Acceptance tests 1-11 automatic in the browser (both set-ups); test 12 drill repeated (identical copy).
- Fixed: Approvals list live; admin's edited AI reply no longer overwritten by a live event; quick
  filter changes no longer lost; leftover server worker processes after a stop.
- Tests: 348 backend passed (10 skipped); 90 browser passed in the development set-up and 90 in
  the release set-up; lint and type check clean.
- Left for the owner: install on the office PC, IT certificate, `docs/UAT_CHECKLIST.md`
  (incl. the unplugged-internet test), merge decision.

## After Day 9: sample handbook in the knowledge base, 9 Dec 2026
The owner's fictional "SmartDesk Sample Knowledge Base Handbook" (PDF) was loaded into the local
database as 30 small topics (46 approved solutions; general topics for both teams), word for word,
through the normal write-submit-approve flow. A first try with whole sections as single solutions
matched badly (3 of 10 questions); those 9 are retired. Its sample tickets SD-1001..1006 were used
as test questions, not as knowledge.
Result: 8 of 11 test questions answered from the right topic; "book a meeting room" refused.
Fixed (with tests): a reply of only "[2]" is no answer; the same topic filed for both teams is one
source; the chat copies all steps of the matching topic; the title is given once to the model.
Still seen: the model can drop a safety line (laptop smoke warning). Tests: 337 backend passed.
Fixed on 9 Dec (data only, through new approved versions): the FAQ answers no longer start with
"A."; the escalation table is also filed as six small "Which team handles ...?" solutions (one per
category, both teams), so "who handles a printer problem?" now finds the right row.

## Day 9: done (hardening), 8 Dec 2026, Windows only
Branch `feat/day-09-hardening` (from `feat/day-08-ai`).

Security review of the Day 8 AI code. No way found to see other people's data or to get AI
text to an employee without approval. Fixed (each with a test, `tests/test_hardening.py`):
- PDF, Word and PowerPoint text is read in a child process stopped after 60 s (zip bombs, slow PDFs).
- Photos over 40 million pixels are not given to OCR.
- A draft that stopped the server more than 5 times becomes `failed` (no endless loop).
- At most 20 complaints per person per hour (429 `too_many_complaints`), so nobody floods the AI.
- The attachment block in the prompt is escaped twice (defence in depth).
- The staff chat answered a new, unrelated question from the previous question's topic (found
  by the browser run). Now only short follow-ups (5 words or fewer) are searched with the previous one.

AI evaluation (`scripts/ai_eval.py`, real models, 42 complaints incl. Hindi): the right solution
came first for 31 of 32; all 10 unrelated refused (highest 0.546). At 0.58: 28 drafted, 0 wrong
drafts, 3 sent to the team. **0.58 kept** (decision 37). Found and fixed: `>` came back as `›`.
Seen: one draft left out a safety step; the admin must compare with the sources.

Load test (`scripts/load_test.py`, 50 people, 5 rounds, real AI, 300 fake solutions):
- Run 1: 1,103 requests, **0 errors**, but plain pages slowed to 0.8 s typical, 3.7-5 s for the
  slowest 5%, 7.7 s at worst. Cause: while the model wrote drafts the CPU was full, and each search
  waiting for a meaning vector held one of the server's 40 threads.
- Fix: at most 4 searches wait for the AI, for 3 s at most, then keyword results (decision 42).
  Background jobs and the staff chat may wait longer.
- Run 3 (after the fix): **0 errors, 0 "busy"**, 35 s instead of 64 s. Plain pages 0.41-0.57 s
  typical, 1.1-1.4 s for the slowest 5%, 1.8 s at worst. Search and self-help 3.5-4 s typical
  while 100 drafts were being written (0.8 s on a quiet server with 300 solutions). Chat 4.5 s.
- All 100 drafts finished in about 6 minutes (24 ready, 76 no match, 0 failed, 0 lost).
  300 solutions were read for meaning search in 3.5 minutes. Database container: 230 MB.
- Sign-in takes about 1.2 s when 50 people sign in at the same moment (Argon2 is slow on purpose).

Backup and restore (`deploy\backup.ps1`, `deploy\restore.ps1`): backed up the real database and
uploads, restored into a separate database, every table count, audit row and file identical, the
app signed in, opened complaints, downloaded the file and searched on the copy. A damaged backup
is refused (checksum), and the live data is never overwritten without `-Force`.

Accessibility: the axe checker (`@axe-core/playwright`, approved) now runs on every screen and
scenario, light and dark, together with our own checks. It found no problems.

Tests: **335 backend** (11 new hardening tests, fake AI), 10 opt-in skipped; **7 real-model** tests passed again; **79 browser** (3 new axe tests; axe also inside the 8 scenario checks); lint and type check clean. Real Defender tests not re-run (upload code unchanged).

Cut: step-up (password again) for reject and user management (decision 40).
Not tested: Edge, Firefox, Linux (skipped on instruction); a real second device and Narrator
(`docs/MANUAL_TESTS.md`); load on the real server hardware; a memory limit for the file reader.
Next: Day 10, offline install, release, acceptance tests, handover.


## Day 8: done (the AI), 8 Dec 2026, Windows only
Branch `feat/day-08-ai` (from `feat/day-07-knowledge`).

Built:
- `backend/app/ai/ai_client.py`: the only file that talks to Ollama (a test enforces rule 9).
- Meaning search (pgvector, bge-m3) over approved solutions and their PDF/DOCX/PPTX/TXT documents,
  together with keyword search; keyword only when the AI is away. Migration 0008.
- A background worker writes an AI draft for every new complaint with numbered sources.
  No solution closer than 0.58: no draft, nothing invented (rule 7). Employee text is data (rule 8).
- The team admin edits and approves the draft; only then the employee sees the answer and the
  documents, and the complaint is resolved (rule 6). Reject and "write a new draft" too.
- Employees: self-help search and suggestions while typing (approved text only, feature flag).
  Staff: assistant chat with sources. OCR of photos (English, Hindi, feature flag).
- API v0.8, DECISIONS 28-36, SECURITY, DESIGN. Packages pypdf and python-pptx (approved).

Measured on this PC (CPU only): meaning search 0.4 s; a draft 10-20 s once the model is loaded.
Right matches 0.63-0.72 (Hindi too), unrelated 0.37-0.50.

Tests: **324 backend** (fake AI) + **7 real-model Checkpoint 2** (known, Hindi, 3 unknown,
retired, injection) + **3 real Defender**; **76 browser**; lint and type check clean.
Found and fixed: draft result could be thrown away (caught in review); tests silently used the
real Ollama; steps lost their line breaks; blank chat page in new Chrome; skipped heading level;
"server not responding" on new complaints (JSON null treated as broken); double notifications.

Not tested: Edge, Firefox, Linux (skipped on instruction); real second device and Narrator
(`docs/MANUAL_TESTS.md`); a large knowledge base and many users at once (Day 9).
Cut: live typing of chat answers.
Note: the PC went to sleep during one test run (1.4 h, 3 failures from "network suspended").
Next: Day 9 hardening.


## After Day 7: the untested items, 8 Dec 2026
- Real Word, Excel, PowerPoint and the Windows PDF engine open the uploaded files and both
  reports; every download is byte for byte the original.
- **Found:** a virus file crashed the upload (500), and a virus inside a PPTX was stored.
  **Fixed:** `app/scanning.py` scans every upload with Windows Defender
  (`MALWARE_SCAN=defender` in `.env`), refuses and audits flagged files, and refuses
  uploads if the scanner cannot run. Files uploaded earlier were not rescanned.
- All browser tests pass through the PC's network address (not only localhost).
- **Found:** every page had the same tab title and page changes were not announced. Fixed.
- Still needs a person: `docs/MANUAL_TESTS.md` (second device, Narrator). Edge, Firefox and
  Linux skipped on the owner's instruction.


## Day 7: done (solutions and knowledge), 7 Dec 2026, Windows only
Branch `feat/day-07-knowledge` (from `feat/day-06-notifications-reports`). Linux work stays parked
on `fix/linux-release-tests` (decision 13).

Built:
- Solutions with numbered versions (draft, waiting, approved, sent back, replaced). A draft is
  private to its author; a version is frozen once sent for approval; changes mean a new version.
- Independent approval: only an approver, never the author, and the super admin has no bypass.
  Checked in code and by the database (one open and one approved version per solution; the
  reviewer is never the author).
- Step-up: approve and retire need the password again, with the sign-in attempt limit.
- Retire (hidden, reason + password) and restore (new version that must be approved).
- Documents on a version: PDF, DOCX, PPTX, TXT (content checked; old .doc/.ppt refused).
- Keyword search over approved versions of active solutions only; team separation; employees no access.
- Approvals screen, Solutions list/editor/detail, Contact Us (super admin edits), About, Docs.
- Migration 0007 (up and down tested). API v0.7, DECISIONS 20-27, SECURITY updated.
  `docs/API.md` changed by the agent alone because the second developer has not joined (solo mode).

Tests: **287 backend** (51 new), **67 browser** (8 new), lint and type check clean.
Found and fixed: team "uncertain" gave 403 instead of 422; a Day 4 browser test that could grab the
wrong "Action by" element; a Day 7 test that matched the same sentence twice.

Not done / not tested: Edge and Firefox; opening the documents in real Office; malware scanning;
second computer; screen reader. Meaning-based search is Day 8.
Next: Day 8, the AI (adapter file, embeddings, drafts with sources, chat). Needs the Ollama
service and models: I must ask before downloading anything.


## Day 6: done (notifications, reports, "Is it fixed?"), 7 Dec 2026, Windows only
Branch `feat/day-06-notifications-reports` (from `fix/linux-release-tests`). Owner: run on
Windows until told to switch to Linux (decision 13); the Linux work is committed and pushed
on `fix/linux-release-tests` and unchanged. Windows check first: 186 backend, 50 browser tests.

Built:
- Notifications: saved per person (read/unread), outbox table, live push over WebSocket
  `/api/v1/ws`, bell with unread count, toast and screen-reader announcement. Triggers: new
  complaint (its team), assigned to you, moved to your team, status change (to the owner and
  the person working on it), message and internal note (to the right people only), resolved,
  closed, reopened. Nobody is told about their own action.
- "Did this solve your problem?": Yes closes the complaint; No reopens it with a reason.
- Reports: Excel (Summary + one sheet per issue type, empty ones too) and Word, SPIC users only,
  inclusive dates in India time, max 366 days, formula-safe, audited.
- Migration 0006 (`notifications`, `outbox_events`, permission `reports.view`); up and down tested.
- New package `openpyxl 3.1.5` (approved). Docs: API v0.6, DECISIONS 13-19, SECURITY.

Tests: **236 backend** (50 new), **59 browser** (9 new), lint and type check clean.
Real problems found by the tests and fixed: the new success region clashed with the
page's own `role=status` (broke two Day 2 tests); the "Not fixed" message did not appear
until reload; the unread badge had contrast 2.03 in dark mode (needs 4.5).

Not done / not tested: Edge and Firefox for Day 6 (Chromium only); a real second
computer; screen reader; several server machines; report with thousands of rows
(limit 20,000 is enforced, speed not measured); Word/Excel opened in real Office
(files were opened and read back with python-docx and openpyxl only).
Next: Day 7 solutions and knowledge (versions, independent approval, retire/restore).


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
