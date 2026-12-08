# Design

## Architecture
```
Browser: React app  <--- WebSocket (live alerts)
      | /api (JSON)
FastAPI: auth | tickets | files | notifications | knowledge | ai
      |                 |                  |
PostgreSQL+pgvector   uploads folder   ai_client.py --> Ollama (this PC)
                                       ai worker thread: reads approved solutions, writes drafts
```

## Existing system (from a screenshot, not stored in this repository)
"CMS - Complaint management system" portal for SPIC and G&G users.
Menu: Home, New Issue, Search, Solutions, Report, Contact Us, About, Docs.
Home: search by type or text with start and end date, "New Issue" button, and a table:
Issue_ID, User, Issue_Type, Complaint_Description, Status, Reported_on, Remark, Action_by.

The new frontend keeps these words so users feel at home, with the chosen design below.

## Folders
```
backend/app/        config, main; later one folder per module
backend/tests/
frontend/src/       auth, components, lib, pages, theme.css
frontend/e2e/       browser tests
docs/               plan, API, design, progress, spec
docker-compose.yml  database
```

## Database tables (built day by day with Alembic)
users, sessions, audit_log, issue_types, complaints (day 2) · attachments (day 3) · history (day 4) ·
comments (day 4) · notifications (day 5) · solutions, solution_versions,
solution_files, contacts (day 7) · solution_chunks with vector(1024), ai_drafts (day 8)

## Screen design: CHOOSE A OR B

### A. "Calm Console" (recommended)
Left sidebar, roomy cards, deep blue with teal accent. Easy for first-time users.
```
Employee home
+----------+--------------------------------------------+
| SmartDesk|  Hello, Asha                    (bell) (o) |
| Home     |  +--------------------------------------+  |
| My tickets| |        [ + RAISE AN ISSUE ]          |  |
| Alerts   |  +--------------------------------------+  |
| Profile  |  My tickets                                |
|          |  [SD-12 PC not starting   IN PROGRESS]     |
|          |  [SD-09 Mail error        RESOLVED   ]     |
+----------+--------------------------------------------+

Admin ticket
+------+----------------+-------------------+-----------+
| Menu | Queue (filters)| Ticket detail     | AI draft  |
|      | > SD-12 High   | Description, files| text      |
|      |   SD-11 Low    | Timeline, comments| sources   |
|      |                | [Assign] [Status] | [Approve] |
+------+----------------+-------------------+-----------+
```

### B. "Command Desk"
Top menu, compact tables, charcoal with amber accent. Faster for busy admins.
```
Employee home
+-------------------------------------------------------+
| SmartDesk   Home  Tickets  Alerts          (bell) (o) |
+-------------------------------------------------------+
| Describe your problem... [______________] [ Raise ]   |
| No.    Title             Status        Updated        |
| SD-12  PC not starting   In progress   10:20          |
| SD-09  Mail error        Resolved      Yesterday      |
+-------------------------------------------------------+

Admin ticket
+-------------------------------------------------------+
| Filters: [Status v] [Category v] [Search______]       |
| Table of tickets              | Slide-in drawer:      |
| SD-12 | High | New | 10:20    | detail, files         |
| SD-11 | Low  | ... |          | [Details] [AI draft]  |
+-------------------------------------------------------+
```

| | A | B |
|---|---|---|
| Easy for employees | Better | Good |
| Tickets visible at once | Fewer | More |
| Small screens | Needs stacking | Needs scrolling tables |
| Build effort | Medium | Medium |

**Chosen:** A, "Calm Console" (built on Day 2). Colours and fonts: `frontend/src/theme.css`.

## Rules for either design
- Colours, fonts and spacing live in one theme file. System fonts only (offline).
- Light and dark mode. Keyboard accessible. Responsive.
- Every screen has loading, empty, error and success states.
