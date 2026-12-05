# Progress diary

## Day 1 (Developer A): done
Repository, branches, uv environment, backend skeleton, database. 6 tests passed.
Docker could not start containers on the first day; it worked after the next restart.

## Day 2: done (backend and frontend)
Frontend (built on `dev-frontend`, which now includes `dev-backend`):
- Design A; Vite, React, TypeScript, Tailwind, React Router; shadcn-style components
- Login, sidebar layout, role guards, super admin user management, profile, light/dark
- 20 Playwright tests passed (own database `smartdesk_e2e`); 53 backend tests passed
- Not tested: Edge/Firefox, screen readers, HTTPS, offline machine install
- Report: `docs/Day2_Report.docx`

### Backend details
- Migrations 0001 (users, sessions, audit_log) and 0002 (issue_types, complaints)
- Login, logout, me; 5 roles; login limit; user management; issue type list
- Fake users seeded in the local database
- 53 tests passed (42 s; one earlier run took 7 minutes, cause unknown, not repeated)
- Checked on a running server: all fake users sign in; only superadmin reaches /api/users

### Installed after Day 2 (ready for later days)
- `python-multipart` (uploads, Day 3), `python-docx` (report, Day 5), `bge-m3` (search, Day 7)
- Machine check: all 4 pass (database, Llama 11.0 s, embeddings 0.85 same vs 0.44
  unrelated, Tesseract). 53 tests passed after the installs.
- Day 3 NOT started, on request.

### Developer B must know
`docs/API.md` v0.2: "tickets" are now "complaints", fields follow the existing system,
users have a department. Please review and agree.

### Not done
- Merge `dev-frontend` into `main` (after both developers agree)

### Open questions
1. Is the spelling "Geotoma" or "Geotomo"? What does CSSW stand for?
2. Chat assistant: may it show an approved solution word for word at once, while any
   newly written AI text still waits for admin approval? (Assumed until answered: yes,
   but not built before this is confirmed.)
3. Report: all users or SPIC only? (Assumed: optional department filter.)
4. Must old complaints from the existing system be imported?
5. What status words does the existing system use?

### Schedule risk
Report and chat assistant were added to the 10 days. If late, drop suggestions while
typing and the dashboard first.

## First task next session
Day 3: complaint create/list/view, uploads, protected download.
