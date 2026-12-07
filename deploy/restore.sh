#!/bin/sh
# Restores a backup made by backup.sh. REPLACES the current data.
#   sh deploy/restore.sh backups/20261207-101500
set -eu
cd "$(dirname "$0")/.."
DIR="${1:?give the backup folder, for example backups/20261207-101500}"
ENV_FILE="${ENV_FILE:-.env.prod}"
COMPOSE="docker compose -f compose.prod.yaml --env-file $ENV_FILE"
# shellcheck disable=SC1090
. "./$ENV_FILE"

( cd "$DIR" && sha256sum -c SHA256SUMS )   # stop if a file is damaged

if [ "${CONFIRM:-}" != "yes" ]; then
  printf "This replaces ALL current data with %s. Type yes: " "$DIR"
  read -r answer
  [ "$answer" = "yes" ] || { echo "Cancelled."; exit 1; }
fi

$COMPOSE stop web api
$COMPOSE up -d --wait db
$COMPOSE exec -T db dropdb -U "$POSTGRES_USER" --if-exists --force "$POSTGRES_DB"
$COMPOSE exec -T db createdb -U "$POSTGRES_USER" "$POSTGRES_DB"
$COMPOSE exec -T db pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner < "$DIR/database.dump"

# Uploaded files: empty the folder, then unpack the backup into it.
$COMPOSE run --rm --no-deps -T --entrypoint sh api -c \
  'find /srv/smartdesk/uploads -mindepth 1 -delete && tar xzf - -C /srv/smartdesk' < "$DIR/uploads.tar.gz"

$COMPOSE up -d --wait
echo "Restored from $DIR"
