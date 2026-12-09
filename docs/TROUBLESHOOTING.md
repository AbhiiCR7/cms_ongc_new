# Troubleshooting

## Windows pilot PC (Day 10)

| Problem | Cause and fix |
|---|---|
| Nothing answers after sign-in | Docker Desktop not started yet (wait 2 minutes) or not set to start at sign-in. Task Scheduler > SmartDesk > Last Run Result. Logs: `logs\*.err.log`. |
| `install.ps1`: "bundle files are damaged" | The copy is damaged. Copy the bundle again. |
| `install.ps1`: MISSING Python 3.13 | Install it with "Add python.exe to PATH" ticked, then open a NEW PowerShell window. |
| "running scripts is disabled on this system" | Start scripts with `powershell -ExecutionPolicy Bypass -File ...` as shown. |
| Port 443 already in use (`WinError 10048`) | Another program (IIS, Skype) uses it. Run `install.ps1 -Port 8443` and use `https://<pc>:8443`. |
| `WinError 10013` on start | The port is blocked or reserved: `netsh interface ipv4 show excludedportrange protocol=tcp`; choose another port. |
| Other PCs cannot open it, this PC can | Firewall rule missing: run as administrator `netsh advfirewall firewall add rule name="SmartDesk HTTPS" dir=in action=allow protocol=TCP localport=443 profile=domain,private`. If the network is marked "Public", ask IT to make it "Private" or "Domain". |
| Browser warns "Not secure" | Test certificate. Put IT's certificate in `deploy\certs\smartdesk.crt` and `.key` and restart. |
| Signed in, then signed out at once | `COOKIE_SECURE=true` needs HTTPS. Open `https://...`, not `http://...`. |
| `ConnectionResetError: [WinError 10054]` in the log | A browser closed a connection early. Harmless (Windows only). |
| AI drafts never come | Ollama not running, or a model missing: `ollama list` must show `llama3.1:8b` and `bge-m3`. |
| Text in photos is not read | Tesseract missing, or `TESSERACT_CMD` wrong in `.env`. |

## Linux server (parked)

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
