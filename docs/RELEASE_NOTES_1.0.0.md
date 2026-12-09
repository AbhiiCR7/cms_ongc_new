# SmartDesk AI 1.0.0: pilot release

Date: 9 Dec 2026. Git branch `release/1.0` (not merged to `main`; no tag, on the owner's instruction).
Runs on one Windows PC on the office network, without internet.

## What it does
- **Complaints**: employees raise hardware and software issues with photos and documents
  (PDF, Word, PowerPoint, text, images; scanned by Windows Defender). Keyword rules send each one
  to the right team. Support staff work through a queue: assign, comment, move through the statuses
  (version checks stop two people overwriting each other). Full history on every complaint.
- **Live notifications**: bell and pop-up messages without reloading (WebSocket).
- **Is it fixed?**: the employee confirms, or reopens with a reason.
- **Knowledge base**: solutions with versions, attached documents, approval by **someone other
  than the author** (password asked), retire and restore. Only approved, current versions are searchable.
- **AI (on this PC, Ollama)**: search by meaning (bge-m3), AI draft replies with numbered sources
  (llama3.1:8b), approved by an admin before the employee sees anything; "no good match"
  sends the complaint to the team instead of inventing an answer. Staff assistant chat; employee
  self-help shows approved text word for word. Text in photos is read (Tesseract, English and Hindi).
- **Reports**: Word and Excel for a date range (SPIC).
- **Users and roles**: employee, hardware admin, software admin, approver, super admin.
  Argon2id passwords, lockout after 5 failures, audit log of every important action.
- **Pages**: Contact Us (edited by the super admin), About, Docs per role. Light and dark mode,
  keyboard use and screen readers (WCAG 2.1 AA checked with axe).

## New in Day 10
- The backend serves the built website itself, on **one HTTPS address**, with the security headers
  (CSP, no framing, HSTS); switched on by `WEB_DIST`. No Nginx needed on Windows.
- **Offline Windows install**: `deploy\windows\make-bundle.ps1` (on a PC with internet),
  `install.ps1` (on the office PC, no internet), `start-smartdesk.ps1` (Task Scheduler at
  sign-in), `make-cert.ps1` (test certificate).
- `scripts.create_admin`: the first super admin with their own password (no shared demo password).
- The Approvals list updates live when a solution is sent for approval.
- Fixed: a late live event could put the AI's text back over an admin's edited reply.
- Fixed: two quick filter changes (From date, then To date) could lose the first one.
- Browser tests for the 12 final acceptance tests (`e2e/acceptance.spec.ts`), and the whole
  browser suite in the release setup (`npm run e2e:release`: HTTPS, secure cookies, one address).
- Docs: `INSTALL_WINDOWS.md`, `HANDOVER.md`, `UAT_CHECKLIST.md`.

## Tested
See `docs/daily/DAY-10.md` for the numbers: backend tests, browser tests in both setups, the
offline package install, the HTTPS start script, and the backup-restore drill.

## Not in 1.0 (after the pilot)
Company domain login (LDAPS/SSO), voice, photo vision model, similar-complaint alerts, SLA and
escalation, review dates for solutions, QR device details, verified Hindi search, import of old
complaints, the Linux server set-up (parked, `compose.prod.yaml`).

## Known limits
- One PC, one point of failure. Back up daily and copy backups off the PC.
- An AI draft can leave out a step; the admin must compare it with the sources before approving.
- Password asked again only for approve and retire (not yet for reject and user changes).
- Not tested: Edge and Firefox, the real office PC and network, a real IT certificate, Narrator
  on a second device. The unplugged-internet test is done by the owner (`UAT_CHECKLIST.md`, part A).
- The full list: `docs/SECURITY.md`, "Known gaps".
