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
| 13 | 2026-12-07 | Run and test on Windows only for Days 6-10 until the owner says "switch to Linux". The Linux work (Docker, HTTPS, offline bundle) is parked on `fix/linux-release-tests` | Owner's instruction |
| 14 | 2026-12-07 | **Reports cover SPIC users only** (setting `REPORT_DEPARTMENT`, default `SPIC`) | Owner's answer to open question 3 |
| 15 | 2026-12-07 | Excel and Word are separate downloads; Excel has a Summary sheet and one sheet per issue type, empty ones too | Brief; owner chose both formats |
| 16 | 2026-12-07 | Live notifications: saved list + outbox table + one-second check per server process, no Redis or message broker | Works with 4 processes without extra software; the list is the truth, so a missed push loses nothing |
| 17 | 2026-12-07 | An open WebSocket never refreshes the session's "last seen" | Otherwise an open tab would keep an idle session alive for ever |
| 18 | 2026-12-07 | New package `openpyxl 3.1.5` (+ `et-xmlfile`) for Excel files | Approved by the owner; pure Python, works offline |
| 19 | 2026-12-07 | "Did this solve your problem?" answered only by the person who raised it; Yes closes, No reopens with a reason | Brief: employee confirms fixed or reopens with reason |

## Open questions (blocking items marked)
1. What status words does the existing CMS use? (SOLVED/UNSOLVED mapping to be documented.)
2. What does CSSW stand for? ("Geotomo" now follows the brief.)
3. ~~Report scope~~ Answered 7 Dec 2026: SPIC only (decision 14).
4. Must old complaints be imported? Needs an authorised export.
5. Chat may show an approved solution at once while new AI text waits for approval? Assumed yes.
6. Approved malware scanner for uploads (production must fail closed without one).
7. Production server: OS, GPU, RAM, number of users; identity provider (LDAPS/SSO).
8. Supported languages for the pilot (English, Hindi, Hinglish?) and data retention.
9. May the second developer still join? Until confirmed: solo mode.
