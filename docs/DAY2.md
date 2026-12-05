# Day 2 (backend): database, login and permissions

## Ideas in simple words
| Idea | Meaning | In our code |
|---|---|---|
| Table | A strict spreadsheet | `app/models.py` |
| Primary key | Unique row number (Issue_ID) | `complaints.id` |
| Foreign key | Points to a row in another table | `complaints.user_id` |
| Constraint | Rule the database enforces | status must be in the list |
| Index | Book index for fast search | `reported_on`, `status` |
| Migration | Versioned database change | `migrations/versions/` |
| Hashing | One-way scrambling of passwords | `app/auth/passwords.py` |
| Salt | Random extra so equal passwords look different | same file |
| Session cookie | Wristband after sign-in | `app/auth/sessions.py` |
| Authorization | What your role allows | `app/auth/deps.py` |
| Audit log | Permanent diary | `app/audit.py` |
| Auth adapter | Socket where domain login plugs in later | `app/auth/provider.py` |

## Tables
```
users 1---* sessions
users 1---* audit_log
users 1---* complaints *---1 issue_types
```

## Login, step by step
1. Browser sends username and password with header `X-Requested-With: smartdesk`.
2. Backend checks for 5 failures in the last 15 minutes (then answers 429).
3. The password is hashed and compared with the stored hash.
4. A random token goes into an HTTP-only cookie; only its hash is stored.
5. Every later request looks up the token, then checks the role.

## Commands (run in `backend`, database already started)
| Command | What it does |
|---|---|
| `.venv\Scripts\python -m alembic upgrade head` | Create or update tables |
| `.venv\Scripts\python -m alembic current` | Show the database version |
| `.venv\Scripts\python -m alembic revision --autogenerate -m "text"` | Draft a new migration; read it before applying |
| `.venv\Scripts\python -m alembic downgrade -1` | Undo the last migration (can delete data) |
| `.venv\Scripts\python -m scripts.seed` | Create the fake users |
| `.venv\Scripts\python -m pytest` | Run tests in the separate `smartdesk_test` database |
| `.venv\Scripts\python -m uvicorn app.main:app --reload` | Start the server |

## Try it by hand (second PowerShell window, server running)
```powershell
$h = @{ "X-Requested-With" = "smartdesk" }
$body = @{ username = "spicuser"; password = "<SEED_PASSWORD from .env>" } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8000/api/auth/login -Method Post -Headers $h -Body $body -ContentType "application/json" -SessionVariable s
Invoke-RestMethod http://127.0.0.1:8000/api/auth/me -WebSession $s
Invoke-RestMethod http://127.0.0.1:8000/api/users -WebSession $s   # employee: 403 expected
```

Fake users: superadmin, hwadmin, swadmin, approver, spicuser (SPIC), gguser (G&G).

## Known limits
- Someone who knows a username can lock that account for 15 minutes by guessing.
- The audit log guard stops accidental edits, not a database owner.
- No HTTPS yet; it is required before real use.

## Next (Day 3)
Create and list complaints, file uploads with checks, protected downloads.
