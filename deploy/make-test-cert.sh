#!/bin/sh
# Makes a SELF-SIGNED certificate for testing. Browsers will warn about it.
# On the real server, put the certificate from ONGC IT in deploy/certs/
# as server.crt and server.key instead.
#   sh deploy/make-test-cert.sh [server-name] [server-ip]
set -eu
cd "$(dirname "$0")"
NAME="${1:-smartdesk.local}"
IP="${2:-127.0.0.1}"
mkdir -p certs
if [ -f certs/server.crt ]; then
  echo "certs/server.crt already exists; delete it first to make a new one."
  exit 0
fi
openssl req -x509 -newkey rsa:3072 -sha256 -days 365 -nodes \
  -keyout certs/server.key -out certs/server.crt \
  -subj "/CN=${NAME}" \
  -addext "subjectAltName=DNS:${NAME},DNS:localhost,IP:${IP},IP:127.0.0.1"
chmod 644 certs/server.crt
chmod 600 certs/server.key 2>/dev/null || true
echo "Test certificate made for ${NAME} / ${IP} (valid 365 days)."
