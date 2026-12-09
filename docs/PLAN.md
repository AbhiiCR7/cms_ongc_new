# 10-day plan

From Day 5 on, the controlling brief is `MASTER_PROMPT.md` (kept outside Git); its new
features are added and the rest of this plan is kept. One developer plus the agent
from Day 5 until the owner says the second developer has joined.

Detailed explanations are in `SmartDesk_AI_10_Day_Plan.docx`.

| Day | Developer A (backend, AI) | Developer B (frontend) | Done when |
|---|---|---|---|
| 1 | Repo, backend skeleton, database container, AI speed test | Choose design, Vite project, theme file, light/dark | Both laptops run an empty app |
| 2 | Users, login, password hashing, role checks, audit log, seed users | Login screen, layout, route guards, user management | Five roles sign in; wrong role gets 403 |
| 3 | Tickets, uploads, protected download, keyword classification | Employee home, issue form, My tickets, ticket detail | Files upload safely; no access to others' tickets |
| 4 | Queue filters, assignment, status rules, comments, history | Admin queue, ticket controls, timeline | Forbidden status moves refused |
| 5 | Foundation changes from the new brief: Argon2id, `/api/v1`, request ids, new statuses, versions, permissions table, teams, last super admin | Status words, version checks, stale-edit message | Stale edits refused; 185 backend and 46 browser tests pass |
| 6 | **Done 7 Dec 2026.** Notifications (saved + outbox + WebSocket), **Word and Excel reports** (SPIC), employee confirms fixed or reopens with reason | Bell, live refresh, report screen, "Is it fixed?" | **Checkpoint 1**: full ticket flow, report per category |
| 7 | **Done 7 Dec 2026.** Solutions and knowledge: versions, independent approval, retire/restore, document files; Contact Us, About, Docs | Knowledge base, editor, approver screens, contact/about/docs | Self-approval refused; retired never searchable |
| 8 | **Done 8 Dec 2026.** **AI**: one adapter file, bge-m3, keyword + meaning search, OCR, drafts with sources, human review, chat (text) | Chat screen, AI side panel, source cards | **Checkpoint 2**: known, unknown, retired, injection tests |
| 9 | **Done 8 Dec 2026.** Hardening: security review, accessibility (axe), load, backup and restore, AI evaluation (Edge/Firefox skipped on instruction) | Full Playwright run, UI states | No open critical or high bugs |
| 10 | **Done 9 Dec 2026.** Offline Windows install (bundle, install, start at sign-in, HTTPS), release branch `release/1.0`, acceptance tests, UAT checklist, handover | Production build, LAN test, demo | Works with internet disconnected |

## Added on Day 2 (from the existing system)
Complaint columns, issue types, Word report with start and end date, chat assistant.

## Cut order if late
Voice (speech in and out), suggestions while typing, dashboard, image OCR, Hindi tuning.
Never cut: permissions, approval rules, upload checks, audit log, tests, backup.

## After the pilot
Company domain login (LDAPS), photo vision model, similar-complaint alert, SLA and
escalation, solution review dates, QR device details, verified Hindi search.

## Final acceptance tests
Automatic: `frontend/e2e/acceptance.spec.ts` (tests 1-11, in both browser set-ups). On the office PC: `docs/UAT_CHECKLIST.md`.
- [x] 1. Super admin creates employee, both admins and approver
- [x] 2. Employee raises a hardware issue with photo and PDF
- [x] 3. Hardware admin gets a live notification and opens the files
- [x] 4. Admin resolves it; employee gets "issue resolved"
- [x] 5. Author cannot approve own solution; approver can
- [x] 6. Second employee describes the same problem differently; a draft appears
- [x] 7. Admin approves; employee reads it and downloads the document
- [x] 8. "No" on "Did this solve it?" reopens the ticket
- [x] 9. Unknown issue produces no invented answer
- [x] 10. Employees cannot reach others' tickets or files
- [ ] 11. Everything works with the internet disconnected (automatic part passed: no outside requests; the unplugged test is for the owner, `docs/UAT_CHECKLIST.md` part A)
- [x] 12. Backup restores successfully (drill repeated 9 Dec 2026)
