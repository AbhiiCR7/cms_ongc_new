# Deployment on a Linux server

SmartDesk runs as three Docker containers. Tested on Debian 13 (inside Docker), amd64.

```
 office PCs --HTTPS 443--> [web: Nginx]  --internal network, no internet-->  [api: FastAPI, 4 processes]
                                                                             [db: PostgreSQL 16 + pgvector]
```
- Only **web** opens ports (443, and 80 which redirects to 443).
- **api** and **db** are on an internal network with no route to the internet.
- api runs as a non-root user with a read-only file system; uploads and the
  database are on Docker volumes (`uploads`, `db_data`).

## Server needs
- 64-bit Linux (Ubuntu 22.04+/Debian 12+/RHEL 9+), Docker Engine 24+ with the compose plugin.
- Measured on a 2 GB Docker VM: about 650 MB memory under load (without the AI models).
  Llama 3.1 8B needs about 8 GB more (AI day).
- A certificate from ONGC IT for the server name (`server.crt`, `server.key`).

## First install (with internet, for example a build machine)
```sh
cp deploy/env.prod.example .env.prod      # fill POSTGRES_PASSWORD: openssl rand -base64 32
mkdir -p deploy/certs                     # put server.crt and server.key here
docker compose -f compose.prod.yaml --env-file .env.prod up -d --build --wait
```
Without internet on the server: see `OFFLINE_INSTALL.md`.

## Daily operation
| Task | Command |
|---|---|
| Status | `docker compose -f compose.prod.yaml --env-file .env.prod ps` |
| Logs | `docker compose -f compose.prod.yaml --env-file .env.prod logs --tail 100 api` |
| Restart | `docker compose -f compose.prod.yaml --env-file .env.prod restart` |
| Backup | `sh deploy/backup.sh` (copy `backups/` to another machine) |
| Restore | `sh deploy/restore.sh backups/<date>` |
| Update | load the new bundle, then `up -d --wait --no-build --pull never` |

Schedule the backup every night, for example in `crontab -e`:
`30 1 * * * cd /opt/smartdesk && sh deploy/backup.sh >> backups/backup.log 2>&1`

## Settings (`.env.prod`)
| Name | Meaning |
|---|---|
| `POSTGRES_PASSWORD` | Database password, long and random |
| `BIND_ADDRESS`, `HTTPS_PORT`, `HTTP_PORT` | Where the office reaches the server |
| `WEB_WORKERS` | API processes, about one per CPU core (4 tested) |
| `SEED_PASSWORD` | Only for fake demo users on a test server; empty in production |

## Capacity measured (Docker Desktop laptop, 2 GB VM, 4 processes)
Virtual users fire requests back to back with no pause (much heavier than real people):
| Users at once | Requests | Errors | Median / 95% |
|---|---|---|---|
| 1 | 41 | 0 | 20 ms / 27 ms per page |
| 50 | 1,750 | 0 | 169 ms / 281 ms |
| 100 | 3,500 | 0 | 340 ms / 552 ms |
| 150 | 5,200 | 122 "busy, try again" (503) | no crash or hang |
Repeat the test on the real server: `python -m scripts.load_test --url https://<server>`.
