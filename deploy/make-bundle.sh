#!/bin/sh
# Makes the offline install bundle on a machine WITH internet (or the build server):
#   sh deploy/make-bundle.sh            -> bundle/smartdesk-<version>/
# Copy that folder to the server (USB, internal share) and run deploy/install.sh there.
set -eu
cd "$(dirname "$0")/.."
VERSION="${VERSION:-0.5.0}"
OUT="bundle/smartdesk-$VERSION"
mkdir -p "$OUT/deploy" "$OUT/docs"

POSTGRES_PASSWORD=not-used-for-build docker compose -f compose.prod.yaml --env-file deploy/env.prod.example build
docker image inspect pgvector/pgvector:pg16 >/dev/null 2>&1 || docker pull pgvector/pgvector:pg16
IMAGES="smartdesk-api:$VERSION smartdesk-web:$VERSION pgvector/pgvector:pg16"
echo "Saving images: $IMAGES"
docker save $IMAGES | gzip > "$OUT/images.tar.gz"

cp compose.prod.yaml "$OUT/"
cp deploy/env.prod.example deploy/make-test-cert.sh deploy/backup.sh deploy/restore.sh \
   deploy/seed-demo.sh deploy/install.sh "$OUT/deploy/"
cp docs/DEPLOYMENT.md docs/OFFLINE_INSTALL.md docs/TROUBLESHOOTING.md "$OUT/docs/"

{
  echo "SmartDesk $VERSION, bundle made $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  for image in $IMAGES; do
    echo "$image  $(docker image inspect --format '{{.Id}}' "$image")"
  done
} > "$OUT/VERSIONS.txt"

( cd "$OUT" && find . -type f ! -name SHA256SUMS | sort | xargs sha256sum > SHA256SUMS )
echo "Bundle ready: $OUT"
du -sh "$OUT"
