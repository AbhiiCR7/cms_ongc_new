# Day 5: task and test status

| Task | Status | Evidence |
|---|---|---|
| Argon2id + upgrade of old hashes | Done | `test_new_hashes_are_argon2id`, `test_old_scrypt_hash_still_works_and_is_upgraded_at_login` |
| `/api/v1` everywhere | Done | all suites; e2e "old /api paths are gone" |
| Request id in errors and headers | Done | `test_every_response_has_a_request_id...`, `test_client_cannot_choose_the_request_id`, e2e |
| New statuses and system-only moves | Done | `test_escalate_and_come_back`, `test_approval_states_cannot_be_set_by_hand`, `test_forbidden_moves_are_refused` (all pairs), e2e escalation |
| Optimistic versions | Done | `test_stale_edit_is_refused_and_nothing_is_lost`, `test_stale_status_move_is_refused`, e2e two admins |
| Permissions table | Done | `test_permission_rows_decide_not_the_code`, `test_seeded_grants` |
| Teams and members | Done (not yet used for access) | `test_super_admin_manages_team_members`, `test_only_the_right_people...`, `test_others_cannot_touch_teams` |
| Last super admin | Done | `test_cannot_remove_the_last_active_super_admin`, `test_a_second_super_admin...` |
| Geotomo spelling | Done | `test_issue_type_spelling`, e2e |
| Lock file updated | Done | `uv pip sync --dry-run`: "Would make no changes" |

## Test runs (7 Dec 2026)
| Suite | Command | Result |
|---|---|---|
| Backend | `backend\.venv\Scripts\python -m pytest` | 185 passed, 0 failed (87 s) |
| Browser | `cd frontend; npm run e2e` | 46 passed, 0 failed (1.7 min) |
| Lint | `npm run lint` | 0 warnings |
| Types | `npx tsc -b` | 0 errors |
| Migration | `alembic upgrade head`; `alembic check` | at 0005; no differences |

## Not run
Edge/Firefox, screen reader, HTTPS, offline install, load test, malware scanning.

## Known bugs
None open. Limitation: a stale-edit notice uses the green success banner; a neutral
"info" style would read better (cosmetic).
