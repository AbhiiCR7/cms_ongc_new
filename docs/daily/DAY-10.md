# Day 10: release 1.0

Date: 9 Dec 2026. Branch `release/1.0` (from `feat/day-09-hardening`), pushed. Not merged to
`main`, no tag (owner's instruction). Windows only.

## Done
- The backend serves the built website (`WEB_DIST`) on one HTTPS address with the Nginx security
  headers (`backend/app/web.py`, 8 tests). No Nginx needed on Windows (decision 43).
- `deploy/windows/`: `make-bundle.ps1`, `install.ps1`, `start-smartdesk.ps1`, `stop-smartdesk.ps1`,
  `make-cert.ps1` (decisions 44-45).
- `scripts.create_admin`: the first super admin without the demo password (3 tests, decision 46).
- `frontend/e2e/acceptance.spec.ts`: the final acceptance tests 1-11 as one story with users made on
  screen; it fails if any browser request leaves the computer. `npm run e2e:release` runs every
  browser test in the release set-up (HTTPS, secure cookies, backend serves the site).
- Docs: `INSTALL_WINDOWS.md`, `HANDOVER.md`, `UAT_CHECKLIST.md`, `RELEASE_NOTES_1.0.0.md`,
  TROUBLESHOOTING (Windows), SECURITY, DECISIONS 43-47, PLAN, README.
- Handbook data (before Day 10 code): "A." removed from FAQ answers; escalation table also filed as
  six "Which team handles ...?" solutions.

## Bugs found today and fixed
- Approvals list did not show a new submission until reload (found by acceptance test 5).
- A live event about the same AI draft put the AI's text back over the admin's edit, so the
  employee got the unedited text (found by the release run; regression check added and shown to
  fail without the fix).
- Two quick filter changes lost the first one (From date, then To date) on Queue and Solutions
  (found by the release run).
- Stopping only the main server process left its worker processes running, still using the
  database: the start script now stops the whole tree, and `stop-smartdesk.ps1` also cleans leftovers.

## Tests
- Backend: **348 passed**, 10 opt-in skipped (11 new).
- Browser: **90 passed** in the development set-up and **90 passed** in the release set-up
  (11 new acceptance tests).
- Lint and type check clean.
- Offline packages: 49 wheels (25 MB) installed with `--no-index` into a fresh Python 3.13.
- Bundle 1.0.0 from commit `befd8fb`: 182 MB, 296 files with checksums (without models).
  Trial install from it into a separate folder (path with spaces, separate database project):
  all 9 steps OK; `.env` without BOM, random 48-character password, `COOKIE_SECURE=true`,
  `WEB_DIST` set, file readable only by the account and administrators; start script on HTTPS;
  health and database OK; first super admin signed in with a Secure cookie; stop script stopped it.
- Start/stop script on this PC: HTTPS, headers, deep links, assets cached a year, no server name;
  stop works also after an abrupt end (leftover workers cleaned); the dev server was not touched.
- Backup and restore drill (test 12): restored copy identical (6 users, 5 complaints, 67 approved
  versions, 90 chunks, 398 audit rows, migration 0008).

## Not tested
The real office PC, network and a second PC; the unplugged-internet test (owner, UAT part A);
a real IT certificate; installing the four programs from installers; the bundle with
`-WithModels` (model copy step); Task Scheduler after a real restart and the firewall rule (need an
administrator window); `-DemoUsers`; Edge, Firefox, Linux; Narrator on a second device.

## What is left for the owner
1. Download the four installers into the bundle's `installers\` folder; install on the office PC
   (`docs/INSTALL_WINDOWS.md`).
2. Ask IT for the certificate.
3. Work through `docs/UAT_CHECKLIST.md` and sign it.
4. Decide on merging `release/1.0` into `main`.
