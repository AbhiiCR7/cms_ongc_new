# API contract (draft v0.1, both developers must agree)

## Common rules
- Base path `/api`. JSON, except file uploads (`multipart/form-data`).
- Login sets an HTTP-only, SameSite=Strict session cookie.
- Every request that changes data sends the header `X-Requested-With: smartdesk`.
- Times are ISO 8601 UTC. IDs are integers.
- Errors: `{"error": {"code": "forbidden", "message": "You cannot do this."}}`
- Status codes: 400 bad input, 401 not signed in, 403 not allowed, 404 not found
  (also used when a user may not know the item exists), 409 rule conflict,
  413 file too large, 422 validation, 429 too many attempts, 503 AI unavailable.
- Lists: `?page=1&page_size=20` returns `{"items": [], "total": 0, "page": 1, "page_size": 20}`

## Fixed values
- role: `employee`, `hardware_admin`, `software_admin`, `approver`, `super_admin`
- category: `hardware`, `software`, `uncertain`
- priority: `low`, `medium`, `high`
- ticket status: `NEW`, `ASSIGNED`, `IN_PROGRESS`, `WAITING_FOR_EMPLOYEE`, `RESOLVED`, `CLOSED`, `REOPENED`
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

Approving an AI draft moves the ticket to RESOLVED (allowed from NEW, ASSIGNED,
IN_PROGRESS or REOPENED, through this action only).

## Objects
```json
User   {"id": 1, "username": "emp1", "full_name": "Test Employee", "role": "employee", "active": true}
Ticket {"id": 10, "number": "SD-000010", "title": "PC not starting", "description": "...",
        "category": "hardware", "priority": "medium", "status": "NEW",
        "created_by": {"id": 1, "full_name": "Test Employee"}, "assigned_to": null,
        "created_at": "2026-12-04T09:00:00Z", "updated_at": "2026-12-04T09:00:00Z",
        "files": [{"id": 3, "name": "screen.png", "content_type": "image/png", "size": 20480}]}
```

## Endpoints
| Method and path | Who | Body / notes | Day |
|---|---|---|---|
| GET /health | anyone | `{"status": "ok"}` | 1 |
| GET /health/db | anyone | `{"status": "ok"}`, or 503 `database_unavailable` | 1 |
| POST /auth/login | anyone | `{username, password}` → User | 2 |
| POST /auth/logout | signed in | 204 | 2 |
| GET /auth/me | signed in | User | 2 |
| GET, POST /users | super_admin | create: `{username, full_name, password, role}` | 2 |
| PATCH /users/{id} | super_admin | `{full_name?, role?, active?, password?}` | 2 |
| POST /tickets | signed in | `{title, description}` → Ticket | 3 |
| GET /tickets | signed in | own tickets, or the admin's queue; filters `status`, `category`, `q` | 3, 4 |
| GET /tickets/{id} | owner or admin of category | Ticket | 3 |
| POST /tickets/{id}/files | owner or admin | one file, field `file` | 3 |
| GET /files/{id} | permitted users | download | 3 |
| PATCH /tickets/{id} | admin | `{category?, priority?, assigned_to?}` | 4 |
| POST /tickets/{id}/status | admin | `{status, note?}` | 4 |
| GET, POST /tickets/{id}/comments | owner or admin | `{text, internal}`; employees never see internal | 4 |
| GET /tickets/{id}/history | owner or admin | list | 4 |
| GET /notifications | signed in | own only | 5 |
| POST /notifications/{id}/read | signed in | 204 | 5 |
| WS /ws | signed in | server pushes events | 5 |
| GET, POST /solutions | admin, approver | `{title, category, body, ticket_id?}` | 6 |
| POST /solutions/{id}/versions | admin | new draft version | 6 |
| POST /versions/{id}/files | author | upload document | 6 |
| POST /versions/{id}/submit | author | draft → pending | 6 |
| POST /versions/{id}/approve | approver, not author | 204 | 6 |
| POST /versions/{id}/reject | approver, not author | `{reason}` | 6 |
| GET /search?q= | admin | approved solutions with score | 7 |
| POST /tickets/{id}/feedback | owner | `{solved: true/false}`; false reopens | 7 |
| GET /tickets/{id}/draft | admin of category | draft, sources, score | 8 |
| POST /drafts/{id}/approve | admin of category | `{text}` (may be edited) | 8 |
| POST /drafts/{id}/reject | admin of category | `{reason}` | 8 |
| GET /tickets/{id}/solution | owner | approved reply and files only | 8 |
| GET /suggestions?q= | signed in | titles of approved solutions (feature flag) | 8 |
| GET /dashboard | admin, super_admin | counts and averages (feature flag) | 9 |

Admins: `hardware_admin` sees `hardware` and `uncertain`; `software_admin` sees
`software` and `uncertain`; `super_admin` sees all.

## WebSocket event
```json
{"type": "ticket.created", "ticket_id": 10, "notification_id": 55, "message": "New hardware ticket SD-000010"}
```
Types: `ticket.created`, `ticket.assigned`, `ticket.comment`, `ticket.resolved`,
`ticket.reopened`, `draft.ready`, `solution.pending`.
