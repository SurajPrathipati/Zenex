#!/usr/bin/env sh
set -eu

DUMP_FILE="${1:?Usage: restore.sh <path-to-dump-file>}"
: "${POSTGRES_USER:?Set POSTGRES_USER}"
: "${POSTGRES_DB:?Set POSTGRES_DB}"

docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists \
  < "$DUMP_FILE"

echo "Restore complete from $DUMP_FILE"
