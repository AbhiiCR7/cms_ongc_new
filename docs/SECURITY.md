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

## Known gaps (not yet done)
- Virus scanning uses Windows Defender only (`MALWARE_SCAN=defender`). With `off`, or on Linux (parked), uploads are not scanned; production must not run like that. Files uploaded before 8 Dec 2026 were not rescanned.
- Step-up covers approve and retire only. Reject, user management and role changes do not ask again yet.
- Password-protected or unusual containers may hide content from the scanner; a clean scan is not a guarantee.
- Documents are read on the server (pypdf, python-docx, python-pptx, Tesseract) with page, size and time limits, but not in a separate sandbox process. A hostile PDF could make the worker slow.
- Prompt injection is reduced, not impossible: the human approval of every reply is the real safeguard. The chat answer goes to staff without approval (staff only).
- Report scope is by role and department text (`SPIC`), not by team membership (decision 11).
- Live events are not tested with several server machines (one machine, several processes: tested by design, not by load).
- HTTPS and the offline install are not tested yet (Day 10).
- No load test yet (Day 9).
