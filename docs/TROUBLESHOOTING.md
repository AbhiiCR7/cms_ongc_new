# Troubleshooting

| Problem | Cause and fix |
|---|---|
| Browser warns "not secure" | Test certificate (self-signed). Install the ONGC IT certificate in `deploy/certs/`, then `docker compose ... restart web`. |
| Page slow only when opened as `localhost` on Windows | Windows tries IPv6 first (about 2 s). Use `127.0.0.1`, the server name or its IP. |
| "The server is busy" (503) | All database connections in use. Raise `WEB_WORKERS` if the CPU allows, or `DB_POOL_SIZE`; keep `WEB_WORKERS x (pool + overflow)` below 200. |
| Error with a code like `3f2a9c0d1e4b5a6c` | It is the request id. Search the logs: `docker compose ... logs api | grep 3f2a9c0d1e4b5a6c` |
| api keeps restarting | `docker compose ... logs api`; usually a wrong `POSTGRES_PASSWORD` or the database not ready. |
| Login fails for everyone after restore | The restore replaced users with those in the backup; use their passwords. |
| `install.sh`: checksum FAILED | The copy is damaged. Copy the bundle again. |
| Upload refused with "larger than 20 MB" | Limit `MAX_UPLOAD_MB` in `.env.prod` (Nginx allows up to 25 MB). |
| Scripts fail on Windows Git Bash with odd paths | Git Bash rewrites `/paths`; run with `MSYS_NO_PATHCONV=1` (not needed on Linux). |
| Browser tests fail with "username taken" | They expect an empty test database: `docker compose ... down -v`, `up -d --wait`, `sh deploy/seed-demo.sh`. |
