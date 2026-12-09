# Day 10: task and test status report

## Tasks

- Backend serves the built website on HTTPS with security headers: done, 8 tests
- First super admin script: done, 3 tests
- Windows bundle, install, start and certificate scripts: done
- Acceptance tests 1-11 in the browser (both set-ups): done
- Backup and restore drill (test 12): repeated, identical
- Docs: INSTALL_WINDOWS, HANDOVER, UAT_CHECKLIST, RELEASE_NOTES_1.0.0, DECISIONS 43-47, SECURITY, TROUBLESHOOTING, PLAN, PROGRESS
- Release branch release/1.0 pushed; no merge to main, no tag (owner's instruction)

## Tests

- Backend (pytest, fake AI): 348 passed, 10 opt-in skipped
- New Day 10 backend tests: 11 (tests/test_web.py: website serving, headers, ../ tricks, first super admin)
- Browser, development set-up: 90 passed (79 earlier + 11 acceptance)
- Browser, release set-up (HTTPS, one address): 90 passed (the whole suite on HTTPS, one address)
- Acceptance tests 1-11 (automatic): passed in both set-ups; no request left the computer
- Offline package install: 49 wheels installed with --no-index into a fresh Python 3.13; all imports work
- Start script on this PC: HTTPS on port 8443: home page, deep links, assets cached a year, JSON 404 for unknown API paths, all headers, no server name, plain HTTP refused
- Bundle 1.0.0 (commit befd8fb): 182 MB, 296 files with checksums (without the AI models)
- Trial install from the bundle: separate folder and database: all 9 steps OK, started on HTTPS, first super admin signed in with a secure cookie, stopped cleanly
- Stop script: stops the server and its workers, also after an abrupt end; the dev server was not touched
- Backup and restore drill (test 12): copy identical: 6 users, 5 complaints, 67 approved versions, 90 chunks, 398 audit rows
- Lint and type check: clean

## Problems found and fixed

- The approver's Approvals page did not show a new solution until it was reloaded, although the bell rang. Found by the acceptance test (the approver was already on that page). Fixed: the page reloads its list on every live solution event.
- An admin's edited AI reply could be replaced by the AI's own text when a late live event reloaded the draft panel, so the employee got the unedited text. Found by the release test run. Fixed: the reply box is refilled only when the draft itself changes. The new check was shown to fail without the fix.
- Choosing 'From date' and then 'To date' quickly could lose the 'From date' (Queue and Solutions pages). Found by the release test run. Fixed: each change starts from the newest filters.
- Stopping only the main server process left its worker processes running, still connected to the database. Fixed: the start script stops the whole process tree, and the new stop-smartdesk.ps1 also cleans up leftovers.
- Windows PowerShell 5.1 stops a script when a program writes to its error output while that output is hidden (Docker does this while starting). Helpers now run such programs with a softer error setting.
- Start-Process does not put quotes around arguments; this PC's folder has spaces. The certificate paths are quoted now (found when the server would not start).
- My first package check imported 'pgvector' as a Python package; SmartDesk does not use one (the vectors are plain SQL). Corrected the check, not the code.
- Windows logs 'ConnectionResetError 10054' when a browser closes a connection early. Harmless; written in TROUBLESHOOTING.md.

## Not done / not tested

- The real office PC, its network and a second PC on it.
- The test with the internet unplugged: for you, docs/UAT_CHECKLIST.md part A (the automatic part passed).
- A real IT certificate (only the test certificate).
- Installing Python, Docker Desktop, Ollama and Tesseract from the installers (this PC already has them).
- The bundle with -WithModels (copying the AI models); the models were already on this PC.
- Task Scheduler start after a real restart, and the firewall rule (both need an administrator window).
- Edge, Firefox and Linux (skipped on instruction); Narrator on a second device.
