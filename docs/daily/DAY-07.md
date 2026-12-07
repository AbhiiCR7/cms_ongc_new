# Day 7: solutions, knowledge, Contact Us, About, Docs

Date: 7 Dec 2026. Branch `feat/day-07-knowledge`. Windows only.

## Done
- Solutions with versions (draft, waiting, approved, sent back, replaced); frozen after submit.
- Independent approval (approver only, never the author, no super admin bypass), password asked again.
- Retire and restore (restore needs a new approval). Nothing is deleted.
- Documents: PDF, DOCX, PPTX, TXT. Keyword search of approved versions only.
- Approvals, Solutions, Contact Us (super admin edits), About, Docs screens.
- Migration 0007. API v0.7. DECISIONS 20-27. SECURITY updated.

## Tests
- Backend 287 passed. Browser 67 passed (Chromium). Lint and type check clean.

## Not tested
Edge, Firefox, real Office, malware scan, second computer, screen reader, Linux.

## Next-session prompt (Day 8)
Read docs/PROGRESS.md, PLAN.md, API.md, DESIGN.md. Windows only. Start Day 8, the AI:
one adapter file `backend/app/ai/ai_client.py`, bge-m3 embeddings, meaning-based search over
approved solutions, OCR, drafts with sources for admin approval, chat. Ask before installing
or downloading Ollama or models. Show the plan first.
