# Day 9: task and test status report

## Tasks

- Security review of the AI code: done, 5 fixes with tests
- AI evaluation with 42 complaints: done, 0.58 kept
- Load test with the AI busy: done, 1 slowdown found and fixed
- Backup and restore on Windows: done and drilled
- Accessibility with axe: done, no problems
- Docs: API v0.9, DECISIONS 37-42, SECURITY, PROGRESS, PLAN
- Cut: password again for reject and user management

## Tests

- Backend (pytest, fake AI): 335 passed, 10 opt-in skipped; real models 7 passed
- New hardening tests: 10 (tests/test_hardening.py)
- AI evaluation, real models: 42 complaints (scripts/ai_eval.py)
- Load test, real AI: 3 runs, 0 errors in every run
- Backup and restore drill: passed: copy identical, app works on it, damaged backup refused
- Browser (Playwright, Chromium, now with axe): 79 passed
- Type check and lint: clean

## Problems found and fixed

- Load test: while the AI was busy, every page slowed down (worst 7.7 s). Searches waiting for the AI held the server's 40 worker threads. Fixed: at most 4 searches wait, for 3 s, then keyword results. Worst page now 1.8 s.
- After that fix, half of the staff assistant questions got 'busy'. The assistant now waits longer for its search, because it waits for the AI anyway. Third run: all answered.
- AI evaluation: the AI wrote 'File › Options' instead of 'File > Options'. Our own safety cleaning had changed the sign. The real sign is now put back.
- AI evaluation: one draft left out 'Do not turn the antivirus off'. Not fixable in code; the admin must compare the draft with its sources (written in SECURITY.md).
- Browser run: the staff assistant answered 'how do I book a meeting room?' with the VPN solution of the question before, because both questions were searched together. Now a full new question is searched alone; only a short follow-up (5 words or fewer) keeps the earlier topic.
- A Day 8 test compared two Word files made a moment apart; a Word file stores the time, so it failed when the clock ticked. The test file is now made once.
- My own checks had two mistakes (wrong search address, relative folder) - caught because the restore check failed, then fixed.

## Not done / not tested

- Edge, Firefox and Linux (skipped on your instruction).
- A real second device and a real screen reader: docs/MANUAL_TESTS.md for you.
- Password again for reject and user management: cut for time (decision 40).
- Load on the real server machine; this PC runs the AI, database and browser together.
- A memory limit for the document reader (Windows has none built in); the time limit works.
