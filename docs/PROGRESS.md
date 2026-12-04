# Progress diary

## Day 1 (Developer A): NOT COMPLETE, database blocked

### Done
- Private GitHub repository connected; branches `main`, `dev-backend`, `dev-frontend`
- Shared docs, .gitignore, .env.example
- uv virtual environment (Python 3.13), 36 packages, `backend/requirements.lock.txt`
- Backend skeleton: `/api/health`, `/api/health/db`, settings, database module
- Machine check script `backend/scripts/check_setup.py`
- Database image `pgvector/pgvector:pg16` downloaded

### Test results
- pytest: 4 passed, 2 failed (both need the running database)
- Real server: /api/health 200; /api/health/db 503 (expected while database is down)
- Machine check: Llama PASS (9.7 s short reply), Tesseract PASS (eng, hin),
  Database FAIL, Embeddings FAIL (model not downloaded)

### Blockers
1. Docker Desktop cannot start ANY container (they stay "Created"), including a
   test container with no ports or volumes. A Docker Desktop restart did not help.
   Next: restart the laptop, then `docker compose up -d --wait` and run pytest.
2. `bge-m3` download stopped on request. Needed by Day 7.

### Notes
- `dev-backend` is not pushed until the database tests pass.
- Another PostgreSQL uses port 5432; ours uses 5433.
- llama3.1:8b runs on CPU, about 10 tokens/s.

### Waiting
- Images of the existing CMS and the wanted database columns (before Day 2 tables)
- Design choice A or B (Developer B)

### First task next session
Fix Docker, get all 6 tests green, push `dev-backend`.
