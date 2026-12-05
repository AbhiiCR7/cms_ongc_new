# API contract (draft v0.2, both developers must agree)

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
           "resolved_on": null, "remark": null, "action_by": null, "files": []}
```
Column names of the existing system: Issue_ID = `id`, User = `user`, Issue_Type = `issue_type`,
Complaint_Description = `description`, Status = `status`, Reported_on = `reported_on`,
Remark = `remark` (action taken), Action_by = `action_by`.

Issue types: Omega, Paradigm, Geotoma, HRS, CSSW (software team), Hardware (hardware
team), Other (uncertain). `team` is the same value as "category" elsewhere in this file.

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
| POST /complaints/{id}/files | owner or admin | one file, field `file` | 3 |
| GET /files/{id} | permitted users | download | 3 |
| PATCH /complaints/{id} | admin | `{issue_type_id?, team?, priority?, action_by?, remark?}` | 4 |
| POST /complaints/{id}/status | admin | `{status, note?}` | 4 |
| GET, POST /complaints/{id}/comments | owner or admin | `{text, internal}`; employees never see internal | 4 |
| GET /complaints/{id}/history | owner or admin | list | 4 |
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
