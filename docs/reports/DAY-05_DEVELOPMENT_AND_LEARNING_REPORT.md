# Day 5: development and learning report

## What changed and why, in simple words
**Argon2id.** A password is never stored, only a "fingerprint" that is slow to compute.
Argon2id is the current recommended way: it needs a lot of memory, so guessing on
special hardware is expensive. Old fingerprints (scrypt) still work; at the next
sign-in, when the real password is in hand, the fingerprint is replaced.

**`/api/v1`.** A version in the address lets a future `/api/v2` change shapes without
breaking screens that still use v1.

**Request id.** Every answer carries a short code (`X-Request-ID`). When a user reports
"it failed", they quote the code and the server log shows exactly that request.

**New statuses.** `ESCALATED`: handed up because the team cannot or may not decide.
`WAITING_FOR_APPROVAL`: a drafted resolution waits for an independent approver. That
second one is entered and left only through the approval steps, so a button can never
skip the approver.

**Optimistic versions.** Two admins open complaint #12 (version 3). The first saves:
version 4. The second still says "I was looking at version 3", so the server refuses
(409) instead of silently overwriting. The screen loads version 4 and asks to try again.
"Optimistic" because nobody is locked out while just reading.

**Permissions table.** "Who may do what" is now data (`role_permissions`), not code.
Giving the approver another right is a row, not a new release.

**Last super admin.** The system must never lose its last administrator. Rows are
locked while checking, so two admins removing each other at once cannot both succeed.

## How the pieces connect
```
Browser --(version, X-Requested-With)--> /api/v1 route
   route -> current_user -> require_permission (role_permissions)
         -> load complaint, lock row, compare version (409 if stale)
         -> workflow.staff_moves (409 if not allowed) -> save, history, audit
   every response: X-Request-ID; every error: {code, message, details?, request_id}
```

## Files, one line each
- `backend/app/auth/passwords.py`: Argon2id hash/verify; `needs_upgrade` for old hashes.
- `backend/app/auth/provider.py`: upgrades old hashes after a correct sign-in.
- `backend/app/errors.py`, `main.py`: request ids, uniform errors including 500.
- `backend/app/complaints/workflow.py`: full move table, `SYSTEM_ONLY`, `staff_moves`.
- `backend/app/complaints/manage.py`: version check before any change.
- `backend/app/auth/deps.py`: `has_permission`, `require_permission`.
- `backend/app/users/teams.py`: team members API. `users/router.py`: last super admin.
- `backend/migrations/versions/0005_foundation.py`: all database changes of the day.
- `frontend/src/components/complaint/ManagePanel.tsx`: sends `version`, handles stale.
- `frontend/src/lib/api.ts`: `/api/v1`, error `code` and `requestId`.

## Problems met
- Migration failed first: Alembic added its name prefix twice
  (`ck_complaints_ck_complaints_status`). Fixed with `op.f()`; the failed run rolled back.
- Tests that compared whole error bodies broke because each now has its own request id;
  they now compare without it.
- I first reported "200 backend tests"; the real count is 185. Corrected.

## Viva questions
| Question | Answer |
|---|---|
| Why Argon2id over scrypt? | Current recommendation (RFC 9106, OWASP); memory-hard, tunable, standard format. |
| How do old passwords keep working? | Both formats are checked; after a correct sign-in the old hash is replaced. |
| What is optimistic locking? | Save only if the version is unchanged; otherwise 409 and reload. |
| Why not just lock the row while the screen is open? | People leave screens open for hours; nobody else could work. |
| Why are some moves "system-only"? | So no button can skip the independent approver. |
| Why permissions in a table? | Changing rights is data, audited, without a code release. |
| Why keep one super admin? | Without one, nobody can manage users; the system is stuck. |
| Why is the request id made by the server? | A client could send a fake or misleading one into the logs. |
