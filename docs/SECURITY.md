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
| Draft solutions (Day 7) | - | `solutions.draft` | `solutions.draft` | - | `solutions.draft` |
| Approve solutions (Day 7) | - | - | - | `solutions.approve`, never own | - |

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

## Known gaps (not yet done)
- No malware scanning of uploads (needs an approved scanner; production must refuse uploads without one).
- No step-up authentication for sensitive actions (planned with solutions, Day 7).
- Report scope is by role and department text (`SPIC`), not by team membership (decision 11).
- Live events are not tested with several server machines (one machine, several processes: tested by design, not by load).
- HTTPS and the offline install are not tested yet (Day 10).
- No load test yet (Day 9).
