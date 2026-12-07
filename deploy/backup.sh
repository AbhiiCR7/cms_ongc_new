#!/bin/sh
# Backs up the database and the uploaded files while the system runs.
#   sh deploy/backup.sh              -> backups/<date>/
# Keep copies on another machine; a backup on the same disk is not enough.
set -eu
cd "$(dirname "$0")/.."
ENV_FILE="${ENV_FILE:-.env.prod}"
COMPOSE="docker compose -f compose.prod.yaml --env-file $ENV_FILE"
# shellcheck disable=SC1090
. "./$ENV_FILE"

STAMP="$(date +%Y%m%d-%H%M%S)"
DIR="backups/$STAMP"
mkdir -p "$DIR"

# -Fc: compressed custom format, restorable table by table.
$COMPOSE exec -T db pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB" > "$DIR/database.dump"
$COMPOSE exec -T api tar czf - -C /srv/smartdesk uploads > "$DIR/uploads.tar.gz"

( cd "$DIR" && sha256sum database.dump uploads.tar.gz > SHA256SUMS )
echo "Backup written to $DIR"
ls -l "$DIR"
