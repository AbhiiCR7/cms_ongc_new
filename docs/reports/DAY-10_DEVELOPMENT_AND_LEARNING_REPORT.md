# Day 10: development and learning report

## What was built

- **One address for everything:** On the office PC the backend now also sends the website (the files made by 'npm run build'). People open https://<pc-name>; the API, the live connection and the website all come from there. Switched on with WEB_DIST in .env, off in development.
- **HTTPS:** uvicorn (our server program) speaks HTTPS itself with a certificate file. The installer makes a test certificate with openssl; IT's real certificate goes in the same two files. Sign-in cookies are sent over HTTPS only (COOKIE_SECURE=true).
- **Security headers:** Every answer carries the same rules the Nginx set-up had: run only our own scripts (CSP), never show inside another site's frame, do not guess file types, send no 'referrer', no camera or microphone, always use HTTPS (HSTS).
- **The bundle:** make-bundle.ps1, on a PC with internet: code of the last commit, the built website, all Python packages as 'wheels' for Windows and Python 3.13 (49 files, 25 MB), the database image (docker save), the two AI models, and a fingerprint (SHA-256) of every file.
- **The installer:** install.ps1, on the office PC without internet: checks the fingerprints and the four programs, writes .env with a random password, loads the database image, installs the packages with 'pip --no-index' (never the internet), copies the models, creates the tables, makes the test certificate, opens the firewall port for the office network only, and registers the start-at-sign-in task. Safe to run again.
- **Start at sign-in:** start-smartdesk.ps1 waits for Docker, starts the database, applies database updates (Alembic), checks Ollama, then starts the server with 2 worker processes and writes logs to logs\.
- **First super admin:** scripts.create_admin asks for a name and a hidden password (twice) and refuses once a super admin exists. No shared demo password on the real PC.
- **Acceptance tests:** frontend/e2e/acceptance.spec.ts plays the 12 final tests from PLAN.md as one story with users the super admin creates on screen. It also records every request the browsers make: none may leave this computer.
- **Release set-up test:** npm run e2e:release runs ALL browser tests the way the office PC runs: the backend serves the built website on HTTPS with secure cookies.

## Viva questions

- Q1. **What does 'offline install' mean here?** The office PC never downloads anything. Everything it needs is prepared on a PC with internet, copied over in one folder, and checked with fingerprints before installing.
- Q2. **What is a Python wheel?** A ready-to-install package file (.whl). With 'pip install --no-index --find-links wheels' pip installs only from that folder and never looks on the internet.
- Q3. **Why one HTTPS address instead of Nginx plus the API?** On Windows it means fewer programs to install and look after. The backend sends the same security headers Nginx did. The Linux set-up with Nginx is kept for later.
- Q4. **What is the 'SPA fallback'?** The website is one page that draws every screen itself. If someone opens /complaints/12 directly, the server must still send index.html, and the page then shows complaint 12. API paths are not caught by this.
- Q5. **Why are asset files cached for a year but index.html never?** Asset names contain a fingerprint of their content, so a new version gets a new name. index.html keeps its name, so the browser must always ask for the newest one.
- Q6. **What does Content-Security-Policy do?** It tells the browser to run only scripts from our own address. Even if someone managed to put a script tag into a page, the browser would refuse to load it from elsewhere.
- Q7. **What is HSTS?** Strict-Transport-Security: once a browser has seen it, it uses HTTPS for this site for a year, even if someone types http://.
- Q8. **Why does the browser warn about the test certificate?** It was signed by ourselves, not by an authority the browser trusts. IT's certificate is signed by the company authority that office PCs trust, so the warning goes away.
- Q9. **How do you know nothing goes to the internet?** Automatically: the acceptance test records every request of every browser window and fails if one goes elsewhere. By hand: the unplugged-internet checklist. By design: no CDN, no web fonts, no telemetry, Ollama on the same PC.
- Q10. **Why a separate script for the first super admin?** So the real PC never needs the shared demo password. It refuses when a super admin exists, so it cannot be used to slip in an extra account later.
- Q11. **Why keep the release on a branch and not merge to main?** The owner decides after the acceptance check on the real PC. A branch can be merged later; an unwanted merge is harder to undo.
- Q12. **What would you do first if SmartDesk does not start after sign-in?** Look at Task Scheduler (last result), check Docker Desktop runs, then read logs\*.err.log. TROUBLESHOOTING.md lists the usual causes.
