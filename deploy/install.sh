#!/bin/sh
# Installs or updates SmartDesk from the offline bundle. Needs Docker with the
# compose plugin, nothing from the internet.
#   cd smartdesk-0.5.0 && sh deploy/install.sh
set -eu
cd "$(dirname "$0")/.."

echo "1. Checking the files are complete and undamaged..."
sha256sum -c --quiet SHA256SUMS

echo "2. Loading the images (no download)..."
gunzip -c images.tar.gz | docker load

if [ ! -f .env.prod ]; then
  cp deploy/env.prod.example .env.prod
  echo "3. Created .env.prod. Fill in POSTGRES_PASSWORD (and ports), then run this again."
  exit 1
fi
grep -q '^POSTGRES_PASSWORD=..' .env.prod || { echo "Set POSTGRES_PASSWORD in .env.prod first."; exit 1; }

if [ ! -f deploy/certs/server.crt ]; then
  echo "3. No certificate in deploy/certs/. Put the ONGC certificate there as server.crt and"
  echo "   server.key, or for a test run: sh deploy/make-test-cert.sh <server-name> <server-ip>"
  exit 1
fi

echo "4. Starting (database changes are applied automatically)..."
docker compose -f compose.prod.yaml --env-file .env.prod up -d --wait --no-build --pull never
docker compose -f compose.prod.yaml --env-file .env.prod ps
echo "Done. Open https://<server-name>:<HTTPS_PORT>/ from an office computer."
