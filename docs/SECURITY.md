# Security

## Permission matrix (pilot)
| Action | Employee | Hardware admin | Software admin | Approver | Super admin |
|---|---|---|---|---|---|
| Raise complaint, see own | yes | yes | yes | yes | yes |
| See team queue | - | hardware + uncertain | software + uncertain | - | all |
| Change complaint (status, team, type, priority, Action by, remark) | - | own team | own team | - | all |
| Read/write internal notes | - | own team | own team | - | all |
| Manage users | - | - | - | - | `users.manage` |
| Manage team members | - | - | - | - | `teams.manage` |
| See solutions (Day 7) | - | `solutions.view`, own team | `solutions.view`, own team | `solutions.view`, both teams | `solutions.view`, both teams |
| Write solutions | - | `solutions.draft`, own team | `solutions.draft`, own team | - | `solutions.draft`, both teams |
| Approve or send back | - | - | - | `solutions.approve`, never own | - (no bypass) |
| Retire a solution | - | `solutions.retire`, own team | `solutions.retire`, own team | - | `solutions.retire` |
| Edit Contact Us | - | - | - | - | `contacts.manage` |
| See and approve AI drafts (Day 8) | - | own team | own team | - | all |
| Ask the staff assistant | - | own team's knowledge | own team's knowledge | both teams | both teams |
| Self-help (approved text only) | yes | yes | yes | yes | yes |
| Read the approved answer of a complaint | own complaints | own team | own team | - | all |
| AI status | - | - | - | - | yes |

The table rows for users, teams and solutions come from `role_permissions`.
Complaint access is decided in `backend/app/complaints/access.py`.

## Controls in place
- Argon2id passwords (old scrypt upgraded at sign-in); 5 failures in 15 minutes blocks.
- Server-side sessions; HTTP-only, SameSite=Strict cookie; only the hash is stored.
- Every changing request needs `X-Requested-With: smartdesk` (blocks forged requests).
- Every request checks the user on the server; hidden and missing items both answer 404.
- Optimistic versions: a stale edit is refused (409), never silently overwritten.
- At least one active super admin always remains (rows locked while checking).
- Uploads: allowed types only, content must match the extension, size and count limits,
  random stored names, downloads always as attachment with `nosniff`.
- Append-only audit log (database trigger). Request id on every response.
- Internal notes never sent to employees, also not in notifications.
- Notifications: each person reads and marks only their own (someone else's looks like "not found").
- Live connection (`/api/v1/ws`): needs a valid session; a page from another website is
  refused (Origin check); closed when the session ends; does not extend the session.
- Reports: permission `reports.view`, only the caller's teams and SPIC users, every download
  audited, `no-store`, formulas in complaint text stored as plain text, control characters removed.
- "Is it fixed?": only the owner, only on RESOLVED, version checked.
- Knowledge: drafts private to the author; a team sees only its own solutions (others answer 404);
  employees have no access; versions frozen from "pending"; the reviewer can never be the author
  (checked in code and by a database constraint); one open and one approved version per solution
  (database); only approved versions of active solutions are searchable.
- Step-up: approving and retiring need the password again, with the same attempt limit as sign-in,
  and wrong tries are written to the audit log.
- Solution documents: PDF, DOCX, PPTX, TXT only, content checked, random stored names, downloads
  as attachment with `nosniff`, visibility same as the version, every download audited.

- AI (Day 8): only `ai_client.py` talks to Ollama (a test checks this). Ollama runs on this PC.
  Only approved versions of active solutions are ever used (checked in every query). Employee
  text and file text are data in marked blocks; `<` and `>` in them are replaced so they cannot
  close a block. A reply must cite a given source. Nothing reaches an employee before a team
  admin approves it; drafts answer 403 to employees. Answer documents only while the solution
  is active. Chat for staff only, their own teams only.

- Day 9 hardening (security review of the AI code, 8 Dec 2026):
  - PDF, Word and PowerPoint text is read in a separate child process, stopped after
    `EXTRACT_TIMEOUT_SECONDS` (60). A zip bomb or a slow PDF cannot freeze the AI worker.
  - Photos over 40 million pixels are never given to OCR (only the header is read).
  - A draft that stopped the server more than 5 times is marked `failed` (no endless retry).
  - One person may raise `COMPLAINTS_PER_HOUR` (20) complaints per hour, so nobody can flood
    the queue and the AI. 429 `too_many_complaints`.
  - The attachment block in the prompt is escaped a second time (defence in depth).
  - Reviewed and found correct: every AI route checks the user on the server; employees get 403
    on drafts and only ever see approved text; answer documents only while the solution is
    active; chat limited to the person's teams; roles in chat limited to user/assistant;
    question and message lengths limited; keyword search escapes `%` and `_`.
- Backup and restore on Windows: `deploy\backup.ps1`, `deploy\restore.ps1` (checksums checked;
  refuses to overwrite live data without `-Force`; tested 8 Dec 2026, see PROGRESS).

- Day 10, Windows pilot PC: the backend serves the website over HTTPS (`--ssl-certfile`), with
  `COOKIE_SECURE=true` and the same headers as the Nginx set-up on every response:
  Content-Security-Policy (`default-src 'self'`, no outside scripts, `frame-ancestors 'none'`),
  X-Frame-Options DENY, X-Content-Type-Options nosniff, Referrer-Policy no-referrer,
  Permissions-Policy (no camera, microphone, location), HSTS. No server banner. Files are only
  served from inside the website folder (tested with `../` tricks). Unknown `/api/` paths stay JSON 404.
- Offline install: every bundle file is checked against SHA-256 before installing; `.env` gets a
  random 48-character database password and its permissions are limited to the account and
  administrators; the database port listens on 127.0.0.1 only; the firewall rule opens only the
  HTTPS port, only for domain and private networks.
- First super admin by `scripts.create_admin` (password typed twice, hidden, Argon2id, audited);
  refused once a super admin exists.
- Browser test: during the whole acceptance story no request went outside the app's own address.

## Known gaps (not yet done)
- Virus scanning uses Windows Defender only (`MALWARE_SCAN=defender`). With `off`, or on Linux (parked), uploads are not scanned; production must not run like that. Files uploaded before 8 Dec 2026 were not rescanned.
- Step-up covers approve and retire only. Reject, user management and role changes do not ask again yet
  (planned for Day 9, cut for time; user management is super admin only).
- The child process that reads documents has a time limit but no memory limit on Windows.
- An AI draft can leave out a step of the solution (seen once in the Day 9 evaluation: "Do not
  turn the antivirus off" was dropped). The admin must compare the draft with its sources.
- The staff chat accepts earlier "assistant" messages from the browser; a staff member could
  fake them. Staff only, and the answer must still cite a real source.
- Password-protected or unusual containers may hide content from the scanner; a clean scan is not a guarantee.
- Documents are read in a child process with a time limit (Day 9), but not in a locked-down sandbox.
- Prompt injection is reduced, not impossible: the human approval of every reply is the real safeguard. The chat answer goes to staff without approval (staff only).
- Report scope is by role and department text (`SPIC`), not by team membership (decision 11).
- Live events are not tested with several server machines (one machine, several processes: tested by design, not by load).
- HTTPS is tested with a test certificate only (Day 10); the real IT certificate and the real office network are not tested.
- One PC runs everything: no second server. The `.env` file holds the database password in plain text (readable only by the SmartDesk account and administrators).
- Load tested with 50 people at once on one Windows PC only (Day 9); not on the real server.
