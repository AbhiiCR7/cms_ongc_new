# 10-day plan

Detailed explanations are in `SmartDesk_AI_10_Day_Plan.docx`.

| Day | Developer A (backend, AI) | Developer B (frontend) | Done when |
|---|---|---|---|
| 1 | Repo, backend skeleton, database container, AI speed test | Choose design, Vite project, theme file, light/dark | Both laptops run an empty app |
| 2 | Users, login, password hashing, role checks, audit log, seed users | Login screen, layout, route guards, user management | Five roles sign in; wrong role gets 403 |
| 3 | Tickets, uploads, protected download, keyword classification | Employee home, issue form, My tickets, ticket detail | Files upload safely; no access to others' tickets |
| 4 | Queue filters, assignment, status rules, comments, history | Admin queue, ticket controls, timeline | Forbidden status moves refused |
| 5 | Saved + WebSocket notifications, **Word report (date range)** | Bell, live pop-ups, **report screen**, remove mock data | **Checkpoint 1**: full ticket flow |
| 6 | Solutions, versions, files, approval rules | Knowledge base, editor, approver screens | Self-approval refused |
| 7 | AI wrapper, text extraction, OCR, embeddings, search | Search, related solutions, "Did this solve it?" | 24 of 30 test questions in top 3; unrelated ones return nothing |
| 8 | **Chat assistant**, draft generation, draft approval, injection tests, suggestions API | **Chat screen**, AI side panel | **Checkpoint 2**: learning loop passes twice |
| 9 | Dashboard data, security review, load test, backup, Dockerfiles | Dashboard, UI states, accessibility, full Playwright, guides | No open critical or major bugs |
| 10 | Offline images and models, install, backups, guide | Production build, LAN test, demo | Works with internet disconnected |

## Added on Day 2 (from the existing system)
Complaint columns, issue types, Word report with start and end date, chat assistant.

## Cut order if late
Suggestions while typing, dashboard, image OCR, user management screen.
Never cut: permissions, approval rules, upload checks, audit log, tests, backup.

## After the pilot
Company domain login (LDAPS), photo vision model, similar-complaint alert, SLA and
escalation, solution review dates, QR device details, verified Hindi search.

## Final acceptance tests
- [ ] 1. Super admin creates employee, both admins and approver
- [ ] 2. Employee raises a hardware issue with photo and PDF
- [ ] 3. Hardware admin gets a live notification and opens the files
- [ ] 4. Admin resolves it; employee gets "issue resolved"
- [ ] 5. Author cannot approve own solution; approver can
- [ ] 6. Second employee describes the same problem differently; a draft appears
- [ ] 7. Admin approves; employee reads it and downloads the document
- [ ] 8. "No" on "Did this solve it?" reopens the ticket
- [ ] 9. Unknown issue produces no invented answer
- [ ] 10. Employees cannot reach others' tickets or files
- [ ] 11. Everything works with the internet disconnected
- [ ] 12. Backup restores successfully
