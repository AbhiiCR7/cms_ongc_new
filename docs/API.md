# API contract (draft v0.4, both developers must agree)

## Common rules
- Base path `/api`. JSON, except file uploads (`multipart/form-data`).
- Login sets an HTTP-only, SameSite=Strict session cookie.
- Every request that changes data sends the header `X-Requested-With: smartdesk`.
- Times are ISO 8601 UTC. IDs are integers.
- Errors: `{"error": {"code": "forbidden", "message": "You cannot do this."}}`
- Validation errors (422) also carry `error.details`: `[{"field": "...", "message": "..."}]`.
- Status codes: 400 bad input, 401 not signed in, 403 not allowed, 404 not found
  (also used when a user may not know the item exists), 409 rule conflict,
  413 file too large, 422 validation, 429 too many attempts, 503 AI unavailable.
- Lists: `?page=1&page_size=20` returns `{"items": [], "total": 0, "page": 1, "page_size": 20}`

## Fixed values
- role: `employee`, `hardware_admin`, `software_admin`, `approver`, `super_admin`
- category: `hardware`, `software`, `uncertain`
- priority: `low`, `medium`, `high`
- complaint status: `NEW`, `ASSIGNED`, `IN_PROGRESS`, `WAITING_FOR_EMPLOYEE`, `RESOLVED`, `CLOSED`, `REOPENED`
- solution version state: `draft`, `pending`, `approved`, `rejected`, `retired`
- draft state: `generating`, `pending`, `approved`, `rejected`, `failed`

## Allowed status moves
| From | To |
|---|---|
| NEW | ASSIGNED |
| ASSIGNED | IN_PROGRESS |
| IN_PROGRESS | WAITING_FOR_EMPLOYEE, RESOLVED |
| WAITING_FOR_EMPLOYEE | IN_PROGRESS |
| RESOLVED | CLOSED, REOPENED |
| CLOSED | REOPENED |
| REOPENED | ASSIGNED |

Approving an AI draft moves the complaint to RESOLVED (allowed from NEW, ASSIGNED,
IN_PROGRESS or REOPENED, through this action only).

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
           "can_manage": false, "next_statuses": []}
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

Issue types: Omega, Paradigm, Geotoma, HRS, CSSW (software team), Hardware (hardware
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
  (`<a href="/api/files/3">`); the session cookie goes with it.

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

## Endpoints
| Method and path | Who | Body / notes | Day |
|---|---|---|---|
| GET /health | anyone | `{"status": "ok"}` | 1 |
| GET /health/db | anyone | `{"status": "ok"}`, or 503 `database_unavailable` | 1 |
| POST /auth/login | anyone | `{username, password}` → User | 2 |
| POST /auth/logout | signed in | 204 | 2 |
| GET /auth/me | signed in | User | 2 |
| GET, POST /users | super_admin | create: `{username, full_name, department?, password, role}`; password 10+ characters | 2 |
| PATCH /users/{id} | super_admin | `{full_name?, department?, role?, active?, password?}` | 2 |
| GET /issue-types | signed in | list of IssueType | 2 |
| POST /complaints | signed in | `{issue_type_id, description}` → Complaint | 3 |
| GET /complaints | signed in | own tickets, or the admin's queue; filters `status`, `issue_type_id`, `team`, `q`, `start_date`, `end_date` | 3, 4 |
| GET /complaints/{id} | owner or admin of category | Complaint | 3 |
| POST /complaints/{id}/files | owner or admin who can see it | one file, field `file` → File (201) | 3 |
| GET /files/{id} | permitted users | download | 3 |
| PATCH /complaints/{id} | team admin | `{issue_type_id?, team?, priority?, action_by_id?, remark?}` → Complaint | 4 |
| POST /complaints/{id}/status | team admin | `{status, note?}` → Complaint | 4 |
| GET /complaints/{id}/assignees | team admin | list of `{id, full_name}` | 4 |
| GET, POST /complaints/{id}/comments | owner or admin | `{text, internal?}` → Comment (201); employees never see internal | 4 |
| GET /complaints/{id}/history | owner or admin | list of History | 4 |
| GET /notifications | signed in | own only | 5 |
| POST /notifications/{id}/read | signed in | 204 | 5 |
| WS /ws | signed in | server pushes events | 5 |
| GET, POST /solutions | admin, approver | `{title, category, body, complaint_id?}` | 6 |
| POST /solutions/{id}/versions | admin | new draft version | 6 |
| POST /versions/{id}/files | author | upload document | 6 |
| POST /versions/{id}/submit | author | draft → pending | 6 |
| POST /versions/{id}/approve | approver, not author | 204 | 6 |
| POST /versions/{id}/reject | approver, not author | `{reason}` | 6 |
| GET /search?q= | admin | approved solutions with score | 7 |
| POST /complaints/{id}/feedback | owner | `{solved: true/false}`; false reopens | 7 |
| GET /complaints/{id}/draft | admin of category | draft, sources, score | 8 |
| POST /drafts/{id}/approve | admin of category | `{text}` (may be edited) | 8 |
| POST /drafts/{id}/reject | admin of category | `{reason}` | 8 |
| GET /complaints/{id}/solution | owner | approved reply and files only | 8 |
| GET /suggestions?q= | signed in | titles of approved solutions (feature flag) | 8 |
| GET /reports/complaints?start_date=&end_date=&department= | admin, super_admin | Word file of complaints and action taken | 5 |
| GET /dashboard | admin, super_admin | counts and averages (feature flag) | 9 |

Admins: `hardware_admin` sees `hardware` and `uncertain`; `software_admin` sees
`software` and `uncertain`; `super_admin` sees all.

## WebSocket event
```json
{"type": "complaint.created", "complaint_id": 10, "notification_id": 55, "message": "New hardware complaint 10"}
```
Types: `complaint.created`, `complaint.assigned`, `complaint.comment`, `complaint.resolved`,
`complaint.reopened`, `draft.ready`, `solution.pending`.
