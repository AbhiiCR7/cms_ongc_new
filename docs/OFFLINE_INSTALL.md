# Offline install (server without internet)

## 1. On a machine with internet and Docker
```sh
sh deploy/make-bundle.sh        # -> bundle/smartdesk-0.5.0/  (about 450 MB)
```
The folder holds: `images.tar.gz` (API, web, database images), `compose.prod.yaml`,
`deploy/` scripts, these docs, `VERSIONS.txt` (image ids) and `SHA256SUMS`.

## 2. Copy the folder to the server
USB disk or internal share, as ONGC IT allows. Check it arrived intact:
`cd smartdesk-0.5.0 && sha256sum -c SHA256SUMS`

## 3. Install
```sh
sh deploy/install.sh            # first run creates .env.prod and stops
nano .env.prod                  # set POSTGRES_PASSWORD (openssl rand -base64 32), ports
# certificate from ONGC IT -> deploy/certs/server.crt and deploy/certs/server.key
sh deploy/install.sh            # loads images, starts, applies database changes
```
`--pull never` and `--no-build` are used: nothing is ever downloaded.

## 4. First super admin
For a demo only: set `SEED_PASSWORD` and run `sh deploy/seed-demo.sh` (fake users).
For real use, the first super admin is created with the bootstrap command (planned with
the hardening day; until then use the demo super admin only on test servers).

## Tested (7 Dec 2026)
Bundle made, the SmartDesk images deleted, bundle loaded with `install.sh` into a new
stack on other ports, all checks and browser tests passed. Not tested: a physically
separate server, other Linux distributions, a real ONGC certificate.
