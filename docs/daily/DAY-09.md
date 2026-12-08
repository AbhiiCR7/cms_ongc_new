# Day 9: hardening

Date: 8 Dec 2026. Branch `feat/day-09-hardening` (from `feat/day-08-ai`). Windows only.

## Done
- Security review of the AI code. Fixed with tests (`backend/tests/test_hardening.py`): documents read
  in a child process with a 60 s limit; huge photos not given to OCR; drafts that keep crashing are
  given up; 20 complaints per person per hour; second escaping of file text; staff chat no longer
  answers a new question from the previous topic.
- AI evaluation (`backend/scripts/ai_eval.py`, real models, 42 complaints): 0.58 kept, 0 wrong
  drafts. Fixed: `>` came back as `›` in AI replies.
- Load test (`backend/scripts/load_test.py`, 50 people, real AI, 300 fake solutions from
  `fake_knowledge.py`): 0 errors. Found and fixed a slowdown while the AI is busy
  (worst page 7.7 s, now 1.8 s).
- Backup and restore for Windows (`deploy\backup.ps1`, `deploy\restore.ps1`), drilled on the real data.
- axe accessibility checker in every browser accessibility test: no problems.
- API v0.9, DECISIONS 37-42, SECURITY, PROGRESS, PLAN.

## Tests
Tests: **335 backend** (11 new hardening tests, fake AI), 10 opt-in skipped; **7 real-model** tests passed again; **79 browser** (3 new axe tests; axe also inside the 8 scenario checks); lint and type check clean. Real Defender tests not re-run (upload code unchanged).

## Cut and not tested
Cut: password again for reject and user management (decision 40). Not tested: Edge, Firefox,
Linux (skipped on instruction); real second device and Narrator (`docs/MANUAL_TESTS.md`); the
real server machine; a memory limit for the document reader.

## Next-session prompt (Day 10)
Read docs/PROGRESS.md, PLAN.md, API.md, DESIGN.md, SECURITY.md. Windows only unless the owner says
"switch to Linux". Day 10: offline install on Windows (no internet: Python wheels, npm build,
Ollama models, Docker image), production build of the frontend, release branch, final
acceptance tests from PLAN.md, handover notes. Merge to `main` only with the owner's go-ahead.
Show the plan first and ask before downloading anything.
