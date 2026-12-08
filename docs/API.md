# API contract (draft v0.9, both developers must agree)

## Common rules
- Base path `/api/v1` (since Day 5; `/api/...` without `v1` no longer exists). JSON, except file uploads (`multipart/form-data`).
- Login sets an HTTP-only, SameSite=Strict session cookie.
- Every request that changes data sends the header `X-Requested-With: smartdesk`.
- Times are ISO 8601 UTC. IDs are integers.
- Errors: `{"error": {"code": "forbidden", "message": "You cannot do this.", "request_id": "3f2a9c0d1e4b5a6c"}}`.
  `request_id` is also in the `X-Request-ID` header of every response and in the server log.
  The server makes it; a value sent by the client is ignored.
- Validation errors (422) also carry `error.details`: `[{"field": "...", "message": "..."}]`.
- Status codes: 400 bad input, 401 not signed in, 403 not allowed, 404 not found
  (also used when a user may not know the item exists), 409 rule conflict,
  413 file too large, 422 validation, 429 too many attempts or complaints, 500 server error, 503 unavailable.
- Lists: `?page=1&page_size=20` returns `{"items": [], "total": 0, "page": 1, "page_size": 20}`

## Fixed values
- role: `employee`, `hardware_admin`, `software_admin`, `approver`, `super_admin`
- category: `hardware`, `software`, `uncertain`
- priority: `low`, `medium`, `high`
- complaint status: `NEW`, `ASSIGNED`, `IN_PROGRESS`, `WAITING_FOR_EMPLOYEE`,
  `WAITING_FOR_APPROVAL`, `ESCALATED`, `RESOLVED`, `CLOSED`, `REOPENED`
- solution version state: `draft`, `pending`, `approved`, `rejected`, `retired`
- AI draft state: `generating`, `pending`, `no_match`, `failed`, `approved`, `rejected`, `replaced`

## Allowed status moves
| From | To |
|---|---|
| NEW | ASSIGNED, ESCALATED |
| ASSIGNED | IN_PROGRESS, ESCALATED |
| IN_PROGRESS | RESOLVED, WAITING_FOR_EMPLOYEE, WAITING_FOR_APPROVAL*, ESCALATED |
| WAITING_FOR_EMPLOYEE | IN_PROGRESS, ESCALATED |
| WAITING_FOR_APPROVAL | RESOLVED*, IN_PROGRESS*, ESCALATED |
| ESCALATED | ASSIGNED, IN_PROGRESS |
| RESOLVED | CLOSED, REOPENED |
| CLOSED | REOPENED |
| REOPENED | ASSIGNED, IN_PROGRESS, ESCALATED |

\* Only through the approval steps (submit a drafted resolution, approve, reject),
never through `POST /complaints/{id}/status` (409 `invalid_status_move`).
`next_statuses` never offers them.

## Objects
```json
User      {"id": 1, "username": "spicuser", "full_name": "Test SPIC User", "department": "SPIC",
           "role": "employee", "active": true}
IssueType {"id": 1, "name": "Omega", "team": "software"}
Complaint {"id": 10, "user": {"id": 5, "full_name": "Test SPIC User"},
           "issue_type": {"id": 1, "name": "Omega"}, "team": "software",
           "description": "Licence error on start", "status": "NEW", "priority": "medium",
           "reported_on": "2026-12-05T09:00:00Z", "updated_at": "2026-12-05T09:00:00Z",
           "resolved_on": null, "remark": null, "action_by": null,
           "files": [{"id": 3, "name": "screen.png", "content_type": "image/png", "size": 20480}],
           "can_manage": false, "next_statuses": [], "version": 3}
Comment   {"id": 1, "author": {"id": 2, "full_name": "Hardware Admin"}, "text": "...",
           "internal": false, "created_at": "..."}
History   {"id": 1, "at": "...", "actor": {"id": 2, "full_name": "..."} or null,
           "field": "status", "old_value": "NEW", "new_value": "ASSIGNED", "note": null}
```
`can_manage` and `next_statuses` are worked out for the person asking: may they
change it, and which status buttons to show (first one = usual next step).
Column names of the existing system: Issue_ID = `id`, User = `user`, Issue_Type = `issue_type`,
Complaint_Description = `description`, Status = `status`, Reported_on = `reported_on`,
Remark = `remark` (action taken), Action_by = `action_by`.

Issue types: Omega, Paradigm, Geotomo, HRS, CSSW (software team), Hardware (hardware
team), Other (uncertain). `team` is the same value as "category" elsewhere in this file.

## Complaints and files (Day 3)
- Who sees a complaint: its owner; `hardware_admin` (hardware, uncertain);
  `software_admin` (software, uncertain); `super_admin` (all). Approvers: 403 on the list.
- A complaint the user may not see answers 404, exactly like a missing one.
- `description`: 1 to 5000 characters after trimming spaces.
- Team: decided by the issue type; for "Other" it is guessed from keywords
  (hardware, software, or uncertain when unclear). Admins can change it on Day 4.
- `GET /complaints`: newest first, `page`, `page_size` (max 100).
- Upload: one file per request, field `file`. Allowed: JPG, JPEG, PNG, PDF, PPTX, TXT.
  The content must match the extension. Limit 20 MB (`MAX_UPLOAD_MB`), 5 files per
  complaint, not on CLOSED complaints.
- Upload errors: 400 `file_rejected`, 413 `file_too_large`, 409 `too_many_files`
  or `complaint_closed`. Download missing on disk: 404 `file_missing`.
- Download: always `Content-Disposition: attachment`. Use a normal link
  (`<a href="/api/v1/files/3">`); the session cookie goes with it.

## Working on complaints (Day 4)
- Only staff of the complaint's team (and `super_admin`) may change it; others get 403
  (or 404 if they cannot see it). Employees never change status, even on their own.
- Filters on `GET /complaints` (all optional, combined with AND, never widen what you see):
  `status`, `issue_type_id`, `team`, `q` (description, user's name, or Issue ID like
  `12` / `#12`; at most 200 characters; `%` and `_` are plain letters), `start_date`,
  `end_date` (`YYYY-MM-DD`, whole days in India time, both included; start after end
  is 422), `mine=true` (Action by = me).
- PATCH: only the fields sent change. `remark: ""` or `null` clears it; other fields
  cannot be null. Changing `issue_type_id` to a software/hardware type also moves the
  team. Moving to a team the current Action by does not belong to clears Action by
  (ASSIGNED goes back to NEW). `action_by_id` must be an active admin of that team or
  the super admin (list: `GET /complaints/{id}/assignees`); setting it on a NEW or
  REOPENED complaint moves it to ASSIGNED. The reply shows the saved complaint even if
  it just left your team (`can_manage` false). CLOSED complaints: 409 `complaint_closed`.
- Status: a move not in the table above is 409 `invalid_status_move`. ASSIGNED with no
  Action by makes the person pressing it Action by. RESOLVED needs a remark first
  (409 `remark_required`) and sets `resolved_on`; REOPENED clears it.
- Comments: 1 to 2000 characters. `internal: true` only for staff who can change the
  complaint (else 403); employees never receive internal notes. Not on CLOSED complaints.
- History: every change, oldest first, with old and new value and who did it.
  Owner and staff can read it.

## Foundation rules (Day 5)
- **Versions.** Every complaint has `version`, which goes up on every save. `PATCH
  /complaints/{id}` and `POST /complaints/{id}/status` must send the `version` the
  screen showed. If the complaint changed since, nothing is saved: 409 `stale_version`.
  The screen then loads the latest version and asks the person to try again.
- **Permissions** come from the `role_permissions` table, not from code.
  Seeded: super_admin `users.manage`, `teams.manage`, `complaints.view_all`,
  `complaints.handle`, `solutions.draft`, `audit.view`; hardware_admin and
  software_admin `complaints.handle`, `solutions.draft`; approver `solutions.approve`;
  employee none. The super admin does **not** approve solutions (separation of duties).
- **Last super admin.** Deactivating or demoting the last active super admin: 409
  `last_super_admin` (rows are locked, so two admins cannot remove each other at once).
- **Teams.** `hardware` and `software` teams with members (super admin manages).
  Members must be active admins of that team or a super admin. Who may handle a
  complaint is still decided by role for the pilot; team membership is recorded for
  reports, notifications and later finer rules.
- **Passwords** are Argon2id. Older scrypt hashes are upgraded at the next sign-in.
- Issue type "Geotoma" is renamed "Geotomo".

## Endpoints
| Method and path | Who | Body / notes | Day |
|---|---|---|---|
| GET /health | anyone | `{"status": "ok"}` | 1 |
| GET /health/db | anyone | `{"status": "ok"}`, or 503 `database_unavailable` | 1 |
| POST /auth/login | anyone | `{username, password}` → User | 2 |
| POST /auth/logout | signed in | 204 | 2 |
| GET /auth/me | signed in | User | 2 |
| GET, POST /users | `users.manage` | create: `{username, full_name, department?, password, role}`; password 10+ characters | 2 |
| PATCH /users/{id} | `users.manage` | `{full_name?, department?, role?, active?, password?}`; 409 `own_account`, `last_super_admin` | 2, 5 |
| GET /teams | `teams.manage` | list of `{id, key, name, members: [{id, full_name}]}` | 5 |
| POST /teams/{id}/members | `teams.manage` | `{user_id}` → Team (201); 409 `already_member` | 5 |
| DELETE /teams/{id}/members/{user_id} | `teams.manage` | 204 | 5 |
| GET /issue-types | signed in | list of IssueType | 2 |
| POST /complaints | signed in | `{issue_type_id, description}` → Complaint | 3 |
| GET /complaints | signed in | own tickets, or the admin's queue; filters `status`, `issue_type_id`, `team`, `q`, `start_date`, `end_date` | 3, 4 |
| GET /complaints/{id} | owner or admin of category | Complaint | 3 |
| POST /complaints/{id}/files | owner or admin who can see it | one file, field `file` → File (201) | 3 |
| GET /files/{id} | permitted users | download | 3 |
| PATCH /complaints/{id} | team admin | `{version, issue_type_id?, team?, priority?, action_by_id?, remark?}` → Complaint | 4, 5 |
| POST /complaints/{id}/status | team admin | `{version, status, note?}` → Complaint | 4, 5 |
| GET /complaints/{id}/assignees | team admin | list of `{id, full_name}` | 4 |
| GET, POST /complaints/{id}/comments | owner or admin | `{text, internal?}` → Comment (201); employees never see internal | 4 |
| GET /complaints/{id}/history | owner or admin | list of History | 4 |
| GET /notifications?unread_only=&limit= | signed in | own only, newest first: `{items: [Notification], unread}` (limit 1-100, default 30) | 6 |
| POST /notifications/{id}/read | signed in | 204; someone else's or missing: 404 | 6 |
| POST /notifications/read-all | signed in | 204; marks all of the caller's own | 6 |
| WS /ws | signed in | server pushes events (see "Live events"); no messages are read from the browser | 6 |
| GET /solutions?status=&team=&q=&waiting=&page=&page_size= | `solutions.view` | `{items: [SolutionRow], total, page, page_size}`; only solutions of the caller's teams with a version the caller may see | 7 |
| POST /solutions | writer of that team | `{title, team: hardware or software, body, complaint_id?}` → Solution (201), version 1 is a private draft | 7 |
| GET /solutions/{id} | `solutions.view`, own team | Solution with the versions the caller may see; others: 404 | 7 |
| POST /solutions/{id}/versions | writer | new draft copied from the latest version (words and documents); 409 `version_open` if one is being written or reviewed, 409 `solution_retired` | 7 |
| PATCH /versions/{id} | author | `{title?, body?}` on a draft; 409 `version_frozen` after submit | 7 |
| POST /versions/{id}/files | author | one document, field `file`: PDF, DOCX, PPTX, TXT; draft only; 5 per version | 7 |
| DELETE /versions/{id}/files/{file_id} | author | 204; draft only; the stored file stays | 7 |
| GET /solution-files/{id} | same as the version | download (attachment, nosniff, audited) | 7 |
| POST /versions/{id}/submit | author | draft → pending; tells the approvers | 7 |
| POST /versions/{id}/withdraw | author | pending → draft | 7 |
| POST /versions/{id}/approve | `solutions.approve`, never the author | `{password}` (step-up) → Solution; older approved version becomes `superseded`; a retired solution becomes active | 7 |
| POST /versions/{id}/reject | `solutions.approve`, never the author | `{reason}` (5-1000 characters) → Solution | 7 |
| POST /solutions/{id}/retire | `solutions.retire`, own team | `{password, reason}` → Solution; no longer searchable | 7 |
| POST /solutions/{id}/restore | writer | starts a new draft; the solution is live again only when it is approved | 7 |
| GET /approvals | `solutions.approve` | pending versions of the caller's teams, oldest first, never the caller's own | 7 |
| GET /search?q= | `solutions.view` | keyword (every word) + meaning search over approved versions of active solutions of the caller's teams; `[{solution_id, version_id, title, team, snippet, score, match: keyword/meaning/both, similarity}]`; header `X-Search-Note: meaning-unavailable` when the AI is away | 7, 8 |
| GET /contacts | signed in | Contact Us list in order | 7 |
| POST, PATCH, DELETE /contacts[/{id}] | `contacts.manage` (super admin) | `{name, position?, email?, phone?, sort_order?}` | 7 |
| POST /complaints/{id}/feedback | owner only | `{version, solved, reason?}` on a RESOLVED complaint → Complaint. `true` closes it; `false` reopens it and needs `reason` (5-1000 characters), which is also added as a message | 6 |
| GET /features | signed in | `{ai, suggestions, image_ocr}` (switched on or off in `.env`) | 8 |
| GET /complaints/{id}/draft | admin of category | latest AiDraft or `null`; employees 403 | 8 |
| POST /complaints/{id}/draft | admin of category | a new draft (201); the waiting one becomes `replaced`; 409 `draft_busy`, `complaint_closed`, `ai_off` | 8 |
| POST /drafts/{id}/approve | admin of category | `{version, text}` (text may be edited; version = the complaint's) → Complaint, now RESOLVED; 409 `not_pending`, `complaint_closed`, `stale_version` | 8 |
| POST /drafts/{id}/reject | admin of category | `{reason}` (5-1000) → AiDraft; the complaint does not change | 8 |
| GET /complaints/{id}/solution | owner or admin of category | the approved answer `{text, approved_by, approved_at, titles, files}` or `null` | 8 |
| GET /complaints/{id}/solution/files/{file_id} | owner or admin of category | a document of the answer (only while its solution is active); audited | 8 |
| GET /self-help?q= | signed in | up to 3 approved solutions word for word `{items: [{solution_id, title, team, body, similarity, files}], mode: meaning or keyword}` | 8 |
| GET /self-help/files/{id} | signed in | a document of an approved version of an active solution; audited | 8 |
| POST /chat | `solutions.view` | `{messages: [{role, content}]}` (1-12, last is the question) → `{answer, found, sources}`; 503 `ai_busy`, `ai_unavailable`, `ai_off` | 8 |
| GET /ai/status | super admin | `{ollama, llm_model, embed_model, versions_indexed, versions_waiting, versions_failed, drafts_generating}` | 8 |
| GET /reports/complaints.docx?start_date=&end_date= | permission `reports.view` | Word file: summary, complaints and action taken | 6 |
| GET /reports/complaints.xlsx?start_date=&end_date= | permission `reports.view` | Excel: `Summary` sheet + one sheet per issue type (even empty) | 6 |
| GET /dashboard | admin, super_admin | counts and averages (feature flag) | 9 |

Admins: `hardware_admin` sees `hardware` and `uncertain`; `software_admin` sees
`software` and `uncertain`; `super_admin` sees all.

## Day 9 rules (hardening)
- **Complaint limit.** `POST /complaints` answers **429 `too_many_complaints`** when the same
  person raised `COMPLAINTS_PER_HOUR` (default 20, `0` = no limit) complaints in the last hour.
  The message says to wait or add details to an open complaint. Each complaint queues AI work.
- **Drafts** that stopped the server more than 5 times become `failed` with a note.
- **Chat** searches the last question alone; a short follow-up (5 words or fewer) is searched
  together with the question before it.
- Nothing else in the contract changed. (v0.9, changed by the agent alone in solo mode.)

## Day 8 rules (AI)
- **Only approved knowledge.** Meaning search, drafts, chat and self-help use only the
  `approved` version of `active` solutions, checked in the query every time (rule 5).
- **Drafts.** Each new complaint gets an AiDraft (`generating`), written in the background.
  No solution closer than `AI_MIN_SIMILARITY` (0.58): `no_match`, the model is not asked and the
  team is told (rule 7). A reply that names none of its sources, or says NO_ANSWER, is also
  `no_match`. The employee's text and file text are put in marked blocks as data (rule 8).
- **Human approval.** Employees never see a draft. They see `final_text` of an `approved` draft
  (rule 6). Approving resolves the complaint; the employee then answers "Is it fixed?".
- **AiDraft** `{id, complaint_id, status, text, sources: [{number, solution_id, version_id,
  title, team, source, similarity, cited, can_open}], best_score, note, model, created_at,
  finished_at, requested_by, reviewed_by, reviewed_at, final_text, reject_reason, can_review}`.
- **Self-help** shows approved solution text exactly as approved (no AI writing), to anyone
  signed in. It replaces the planned `GET /suggestions` (the "suggestions while typing"
  feature uses it, behind `FEATURE_SUGGESTIONS`).
- **Chat** is for staff (`solutions.view`) and their teams only. No fitting solution: a fixed
  "I will not guess" answer, and the model is not asked.
- **AI away:** search and self-help fall back to keywords; drafts wait and retry (5 tries,
  then `failed`); chat answers 503. Complaints are always saved.
- **Notifications:** `draft.ready` and `draft.failed` to the person handling the complaint (or the
  team). `draft.no_match` only when a person asked for the draft (the team already heard about
  the new complaint, and the AI panel shows that nothing fits).

## Day 7 rules
- **Version states:** `draft` (only the author, and the super admin, can see it) → `pending`
  (frozen; visible to the team and approvers) → `approved` (live) or `rejected` (with reason).
  A newer approval turns the old `approved` into `superseded`. Changing words after submit
  means a new version and a new approval. The database allows one open (draft or pending)
  and one approved version per solution, and refuses a reviewer who is the author.
- **Visibility:** hardware admin: hardware solutions; software admin: software; super admin
  and approvers: both. Another team's solution answers 404. Employees get 403 (they read
  approved answers through their own complaint, from Day 8).
- **Step-up:** approve and retire need `password`. A wrong one is 403 `step_up_failed`; the same
  limit as sign-in applies (5 mistakes in 15 minutes, then 429 `too_many_attempts`).
- **Errors:** 403 `own_solution` (author reviewing own version), 409 `not_pending`, `not_active`,
  `not_retired`, `version_open`, `version_frozen`, `solution_retired`, `too_many_files`.
- **Search:** only `approved` versions of `active` solutions. Drafts, pending, rejected,
  superseded and retired never appear. `%` and `_` are plain characters.
- **Retire and restore:** nothing is deleted. A retired solution comes back only when a new
  version is approved ("restore by new reviewed version").
- **Complaint link:** `complaint_id` must be a complaint the caller's team handles. Approving a
  solution does not change that complaint.
- **Notifications** now carry `solution_id` (null for complaints); types `solution.pending`,
  `solution.approved`, `solution.rejected`.

## Day 6 rules
- **Notification** `{id, type, complaint_id, message, created_at, read_at}`. A person gets
  only their own. Nobody is told about their own action. Employees never get
  notifications about internal notes.
- **Complaint** has `can_confirm`: true only for the person who raised it while it is RESOLVED.
- **Reports** cover complaints raised by users whose department is `SPIC` (setting
  `REPORT_DEPARTMENT`; decided by the owner), of the teams the caller handles
  (super admin: all), reported from `start_date` 00:00 to `end_date` 24:00 in `Asia/Kolkata`
  (both days included). Longest period 366 days, otherwise 422. Report columns: the eight
  of the existing table (Issue ID, User, Issue Type, Complaint Description, Status,
  Reported On, Remarks, Action By) plus Department, Team, Priority, Resolved On.
  Text starting with `=`, `+`, `-`, `@` is stored as text in Excel (formula injection).
  Every download is written to the audit log. Files are sent with `Cache-Control: private, no-store`.
- **Feedback errors:** 403 not the owner, 409 `not_resolved`, 409 `stale_version`, 422 reason missing.
- **Delivery:** each notification is saved in `notifications` and `outbox_events` in the same
  transaction as the change. Each server process looks for new events every second and
  pushes them to its own open connections. A browser that was offline reads
  `GET /notifications` when it reconnects: the list is the truth, the push is a shortcut.

## WebSocket event
```json
{"type": "complaint.created", "complaint_id": 10, "notification_id": 55, "message": "New hardware complaint 10"}
```
Types: `complaint.created`, `complaint.assigned`, `complaint.comment`, `complaint.resolved`,
`complaint.reopened`, `draft.ready`, `draft.no_match`, `draft.failed`, `solution.pending`.
(Day 6 sends `complaint.created`, `complaint.assigned`, `complaint.moved`, `complaint.status`,
`complaint.comment`, `complaint.resolved`, `complaint.closed`, `complaint.reopened`.)

Connect to `/api/v1/ws` with the normal session cookie. Refused before opening: no valid
session (close code 4401) or a page from another website (4403). The connection is closed
(4401) when the person signs out, the session expires or the account is deactivated.
An open connection does not count as activity, so it never keeps an idle session alive.
