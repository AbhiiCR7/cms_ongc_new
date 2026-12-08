# Day 8: Day 7 gaps tested, then the AI

Date: 8 Dec 2026. Branches `feat/day-07-knowledge` (gap fixes, pushed) and `feat/day-08-ai`. Windows only.

## Day 7 gaps
- Real Office and the Windows PDF engine open every upload, download and report: done.
- Virus scanning: two real problems found (a crash, a virus inside a PPTX stored). Windows Defender now scans every upload and refuses when it cannot scan.
- Network address: every browser test passes through the PC's LAN address.
- Screen-reader basics: page titles and focus on page change fixed. A real device and Narrator: `docs/MANUAL_TESTS.md`.

## AI (built)
- `backend/app/ai/ai_client.py`, the only file that talks to Ollama.
- Meaning search over approved solutions and their documents (pgvector, bge-m3), keyword fallback.
- An AI draft for every new complaint, with numbered sources, in the background; no close match means no draft and the team is told.
- The team admin edits and approves; the employee sees the answer and documents; complaint resolved.
- Self-help and suggestions while typing for employees (approved text only); staff assistant chat.
- OCR of complaint photos (English and Hindi). Migration 0008. API v0.8. DECISIONS 28-36.

## Tests
- Backend 324 passed, 10 opt-in skipped (fake AI). Real models: 7 passed (Checkpoint 2). Real Defender: 3 passed.
- Browser 76 passed (Chromium). Lint and type check clean.

## Not tested
Edge, Firefox, Linux (skipped on instruction). Real second device and Narrator (manual
checklist). Large knowledge base and many users at once (Day 9). Live typing of chat answers was cut.

## Next-session prompt (Day 9)
Read docs/PROGRESS.md, PLAN.md, API.md, DESIGN.md, SECURITY.md. Windows only; Edge and Firefox
skipped unless the owner says otherwise. Start Day 9 hardening: security review of the Day 8 AI
code, accessibility, a load test (with Ollama busy), backup and restore, and an AI evaluation
with 30+ example complaints to re-check AI_MIN_SIMILARITY. Show the plan first.
