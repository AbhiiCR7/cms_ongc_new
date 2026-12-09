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
| 20 | 2026-12-07 | Knowledge stays separate from complaints: approving a solution (even one written from a complaint) never changes the complaint | Owner's answer; brief allows separating knowledge approval from ticket resolution |
| 21 | 2026-12-07 | Solution documents: PDF, DOCX, PPTX, TXT (content must match, 20 MB, 5 per version). Old .doc and .ppt refused with a clear message | Owner's answer; old formats can hide macros and need an isolated converter |
| 22 | 2026-12-07 | Step-up: approve and retire need the password typed again; wrong tries counted like sign-in (5 in 15 minutes) | Owner's answer; closes a known security gap |
| 23 | 2026-12-07 | Contact Us, About, Docs: neutral content that invents no policy; contacts editable by the super admin; fake contacts only in demo data | Owner's answer |
| 24 | 2026-12-07 | A version is frozen from "pending" on; edits make a new version; approved text is never changed. Enforced in the database (one open, one approved version per solution; reviewer is never the author) | Brief: immutable approval, edits invalidate prior approval |
| 25 | 2026-12-07 | Restore means "start a new version and get it approved"; a retired solution stays hidden until then | Brief: restore by new reviewed version |
| 26 | 2026-12-07 | Solutions have only the hardware and software teams (no "uncertain"); a writer works only in their own team; the super admin writes in both but cannot approve | Teams own their knowledge; decision 10 |
| 27 | 2026-12-07 | Keyword search (every word) in Day 7; meaning-based search is Day 8 | Plan: Day 8 adds bge-m3 |
| 28 | 2026-12-08 | Virus check of every upload with Windows Defender (`MALWARE_SCAN=defender`); flagged files refused and audited; uploads refused if the scanner cannot run | Found by testing: a virus file crashed the upload and a virus inside a PPTX was stored. Defender is already on the PC and works offline |
| 29 | 2026-12-08 | New packages `pypdf 7.3`, `python-pptx 1.0.2` (+ `pillow`, `xlsxwriter`) to read solution documents for meaning search | Approved by the owner |
| 30 | 2026-12-08 | The team admin approves (and may edit) the AI reply; approving resolves the complaint; the employee then answers "Is it fixed?" | Owner's answer; the reply is built only from solutions an approver already approved |
| 31 | 2026-12-08 | Staff get an AI chat with sources; employees get self-help that shows approved solutions word for word, no AI text | Owner's answer; keeps rule 6 |
| 32 | 2026-12-08 | AI drafts are written automatically in the background for every new complaint; staff can ask for a new one | Owner's answer |
| 33 | 2026-12-08 | `AI_MIN_SIMILARITY = 0.58`: measured right matches 0.63-0.70 (Hindi too), unrelated 0.37-0.50 | Measured on this PC with bge-m3; re-check on Day 9 with more examples |
| 34 | 2026-12-08 | No vector index (HNSW) in the pilot: an exact scan of a few thousand pieces takes milliseconds and never misses a result; add an index above about 50,000 pieces | Simpler and exact |
| 35 | 2026-12-08 | The AI worker is one daemon thread per server process; jobs are claimed in the database (`SKIP LOCKED`) with a 10-minute lease | No extra software; stopping the server never waits for a slow reply |
| 36 | 2026-12-08 | A reply must cite at least one given source, otherwise it is treated as "no answer" | A cheap check that the model used the sources (rule 7) |
| 37 | 2026-12-08 | Keep `AI_MIN_SIMILARITY = 0.58` after the Day 9 evaluation (42 complaints: 28 right, 0 wrong drafts, 3 sent to the team, all 10 unrelated refused; highest unrelated 0.546) | 0.56 gives the same; 0.54 starts letting unrelated through; higher only misses more |
| 38 | 2026-12-08 | Documents are read in a child Python process with a 60 s limit | A hostile file can then only waste that process, never the AI worker |
| 39 | 2026-12-08 | At most 20 complaints per person per hour (`COMPLAINTS_PER_HOUR`, 0 = off) | Each complaint queues AI work; nobody can flood the queue. Real users raise far fewer |
| 40 | 2026-12-08 | Step-up for reject and user management postponed (cut on Day 9) | Plan's cut order; user management is super admin only and cookies are HTTP-only and SameSite=Strict |
| 41 | 2026-12-08 | Windows backup = `pg_dump -Fc` written inside the container and copied out, uploads as zip, SHA-256 list | PowerShell pipes damage binary data; the checksum list catches a damaged copy |
| 42 | 2026-12-08 | At most 4 searches wait for a meaning vector at once, for 3 s (`AI_MAX_PARALLEL_EMBED`, `AI_EMBED_WAIT_SECONDS`), then keywords; background jobs and staff chat wait longer | Day 9 load test: waiting searches held the server's threads and slowed every page (7.7 s worst, now 1.8 s) |
| 43 | 2026-12-09 | Windows pilot: the backend serves the built website itself (`WEB_DIST`) on one HTTPS address (uvicorn with the certificate), with the Nginx security headers; no Nginx and no app containers on Windows | One program, one address, fewer parts to install offline; Docker only for the database |
| 44 | 2026-12-09 | Offline install = a bundle folder: source of the last commit, built website, Windows wheels for Python 3.13, `docker save` of the database image, optional Ollama models, `SHA256SUMS.txt`; installers are copied in by hand | Nothing is downloaded on the office PC; damaged copies are caught |
| 45 | 2026-12-09 | Start at sign-in with a Task Scheduler task (not a Windows service) | Docker Desktop only runs inside a signed-in session anyway |
| 46 | 2026-12-09 | First super admin from `scripts.create_admin` (refused once one exists); the demo seed only with `-DemoUsers` | No shared demo password on the pilot PC |
| 47 | 2026-12-09 | Release kept on branch `release/1.0`: not merged to `main`, no tag (owner's instruction) | Owner decides the merge after the user acceptance check |

## Open questions (blocking items marked)
1. What status words does the existing CMS use? (SOLVED/UNSOLVED mapping to be documented.)
2. What does CSSW stand for? ("Geotomo" now follows the brief.)
3. ~~Report scope~~ Answered 7 Dec 2026: SPIC only (decision 14).
4. Must old complaints be imported? Needs an authorised export.
5. ~~Chat for employees~~ Answered 8 Dec 2026: self-help with approved text only (decision 31).
6. Malware scanner: Windows Defender in the pilot (decision 28). Which scanner on Linux?
7. Production server: OS, GPU, RAM, number of users; identity provider (LDAPS/SSO).
8. Supported languages for the pilot (English, Hindi, Hinglish?) and data retention.
9. May the second developer still join? Until confirmed: solo mode.
