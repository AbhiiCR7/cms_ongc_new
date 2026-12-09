# Installing SmartDesk on the office Windows PC (no internet)

For: the person who sets up the pilot PC (IT staff or the developer). About one hour,
plus copying time. The office PC never needs the internet. Everything comes in one folder,
the **bundle**, made on a PC that has internet.

## What the office PC needs
- Windows 10 or 11, 64-bit. At least 16 GB of memory (the AI model uses about 6 GB) and 30 GB of free disk.
- A fixed address on the office network (ask IT for a fixed IP or a DNS name, e.g. `smartdesk-pc`).
- A Windows account that stays signed in. SmartDesk starts when this account signs in.
- Hardware virtualisation switched on (needed by Docker Desktop; on by default on most PCs).

## Step 0: make the bundle (on a PC with internet)
On the development laptop, after the last commit:
```
powershell -ExecutionPolicy Bypass -File deploy\windows\make-bundle.ps1 -Version 1.0.0 -WithModels
```
Result: `bundle\smartdesk-1.0.0\` (about 6 GB with the AI models, about 0.5 GB without).
It holds the code of the last commit, the built website, the Python packages
(`wheels\`), the database image (`images\`), the two AI models (`models\`) and `SHA256SUMS.txt`.

Then download these four installers from their **official sites only** and put them in
`bundle\smartdesk-1.0.0\installers\`:

| Installer | From |
|---|---|
| `python-3.13.x-amd64.exe` | python.org |
| `Docker Desktop Installer.exe` | docker.com |
| `OllamaSetup.exe` | ollama.com |
| `tesseract-ocr-w64-setup-5.x.exe` | github.com/UB-Mannheim/tesseract |

Copy the whole folder to a USB disk or an internal share.

## Step 1: install the four programs (office PC)
Copy the bundle to `C:\SmartDesk` (any folder works). Then run the installers in `C:\SmartDesk\installers`:
1. **Python 3.13**: tick "Add python.exe to PATH". Keep the other defaults.
2. **Docker Desktop**: keep the defaults (WSL 2). Restart Windows if asked. Open Docker Desktop
   once, skip the sign-in, then **Settings > General > tick "Start Docker Desktop when you sign in"**.
   Also **Settings > General > untick "Send usage statistics"** (rule 1: no telemetry).
3. **Ollama**: keep the defaults. It starts by itself at sign-in.
4. **Tesseract**: keep the default folder (`C:\Program Files\Tesseract-OCR`). On the
   "Additional language data" page tick **Hindi**.

Before running an installer, check its signature: right-click > Properties > Digital Signatures.

## Step 2: run the installer script
Open **PowerShell as administrator** (needed only for the firewall rule), then:
```
cd C:\SmartDesk
powershell -ExecutionPolicy Bypass -File deploy\windows\install.ps1 -HostName smartdesk-pc
```
`-HostName` is the name people will type in the browser. The script:
1. checks every bundle file against `SHA256SUMS.txt` (stops if one was damaged while copying),
2. checks the four programs,
3. writes `.env` with a new random database password (only this account and admins can read it),
4. loads the database image into Docker,
5. installs the Python packages from `wheels\` (no internet),
6. copies the AI models into Ollama,
7. creates the database and its tables,
8. makes a **test** HTTPS certificate (see step 4),
9. opens TCP port 443 in the firewall for the office network, and registers the task
   "SmartDesk" that starts everything when this account signs in.

Running it again is safe: every step skips what is already done.
Options: `-Port 8443` (if 443 is taken), `-NoFirewall`, `-NoTask`,
`-DemoUsers` (fake training users: set `SEED_PASSWORD` in `.env` first; never with real staff).

## Step 3: start, and create the first super admin
```
powershell -ExecutionPolicy Bypass -File deploy\windows\start-smartdesk.ps1
```
(After the next sign-in this happens by itself.) In a second PowerShell window:
```
cd C:\SmartDesk\backend
.venv\Scripts\python -m scripts.create_admin
```
It asks for a user name, full name and password (at least 10 characters). It refuses
once a super admin exists. Open `https://smartdesk-pc` and sign in. The super admin adds everyone else
on the **Users** page, and the Contact Us lines on **Contact Us**.

## Step 4: the certificate
The installer makes a test certificate, so the browser warns once ("Not secure"). For the pilot,
ask IT for a certificate for `smartdesk-pc` signed by the company's own authority, and save it as:
- `deploy\certs\smartdesk.crt` (certificate, PEM; add the chain below it)
- `deploy\certs\smartdesk.key` (private key, PEM, without a password)

Then restart SmartDesk (sign out and in, or run the start script again). These files are
never in Git and never in the bundle.

## Step 5: check
Work through `docs/UAT_CHECKLIST.md`, including the test with the network cable unplugged
from the internet (the office network stays connected).

## Where things are
| What | Where |
|---|---|
| Settings and the database password | `C:\SmartDesk\.env` (keep it secret; back it up separately) |
| Uploaded files | `C:\SmartDesk\uploads\` |
| Database | the Docker volume `smartdesk_db_data` |
| Server logs | `C:\SmartDesk\logs\` (one pair of files per start) |
| Backups | `C:\SmartDesk\backups\` (copy them to another machine) |
| AI models | `%USERPROFILE%\.ollama\models` |

Day-to-day running, backups and updates: `docs/HANDOVER.md`. Problems: `docs/TROUBLESHOOTING.md`.
