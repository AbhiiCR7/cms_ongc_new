# Decisions and open questions

## Decided
| # | Date | Decision | Why |
|---|---|---|---|
| 1 | 2026-12-02 | Design A "Calm Console" | Chosen by the owner on Day 2 |
| 2 | 2026-12-04 | Default status words until the existing CMS words are known | No answer yet; one line to change |
| 3 | 2026-12-07 | `MASTER_PROMPT.md` controls from Day 5; its new features are added, everything else is kept | Owner's instruction |
| 4 | 2026-12-07 | Keep the folder layout (`backend/`, `frontend/`); do not move to `apps/api`, `apps/web` | Owner: "keep the rest as it is"; moving would only rename |
| 5 | 2026-12-07 | Repository moved to `AbhiiCR7/cms_ongc_new`; work on branches, never straight on `main` | Owner's instruction |
| 6 | 2026-12-07 | Spec files stay in Git history | Owner's choice when asked |
| 7 | 2026-12-07 | Report in **both** Word and Excel | Owner's choice when asked |
| 8 | 2026-12-07 | Day 5 = foundation changes (Argon2id, `/api/v1`, request ids, statuses, versions, permissions, teams, last super admin, Geotomo) | Owner's choice when asked |
| 9 | 2026-12-07 | `WAITING_FOR_APPROVAL` is entered and left only through the approval steps | Brief: AI and drafts never move a complaint without an authorised approval |
| 10 | 2026-12-07 | Super admin does not hold `solutions.approve` | Brief: no automatic bypass of separation of duties |
| 11 | 2026-12-07 | Who may handle a complaint is still decided by role; team membership is recorded but not yet used for access | Smallest safe step; finer rules need the owner's policy |
| 12 | 2026-12-07 | No Redis or cache server in the pilot | Brief: only if justified; nothing is slow yet |

## Open questions (blocking items marked)
1. What status words does the existing CMS use? (SOLVED/UNSOLVED mapping to be documented.)
2. What does CSSW stand for? ("Geotomo" now follows the brief.)
3. **Report (Day 6):** SPIC users only, or any department chosen on screen? Assumed: department filter, default all.
4. Must old complaints be imported? Needs an authorised export.
5. Chat may show an approved solution at once while new AI text waits for approval? Assumed yes.
6. Approved malware scanner for uploads (production must fail closed without one).
7. Production server: OS, GPU, RAM, number of users; identity provider (LDAPS/SSO).
8. Supported languages for the pilot (English, Hindi, Hinglish?) and data retention.
9. May the second developer still join? Until confirmed: solo mode.
