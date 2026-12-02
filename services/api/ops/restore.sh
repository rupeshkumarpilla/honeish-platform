#!/bin/sh
# Restores a backup set. DESTRUCTIVE for the target database: run against an empty database, then switch traffic.
# Usage: ops/restore.sh <backup-dir> <target-database-url> [storage-dir]
set -eu
DIR="$1"; TARGET=$(printf '%s' "$2" | sed 's#postgresql+psycopg://#postgresql://#')
( cd "$DIR" && sha256sum -c SHA256SUMS )
pg_restore --no-owner --clean --if-exists --exit-on-error --dbname="$TARGET" "$DIR/db.dump"
if [ -n "${3:-}" ] && [ -f "$DIR/storage.tar.gz" ]; then mkdir -p "$3" && tar -C "$3" -xzf "$DIR/storage.tar.gz"; fi
echo "restore complete; run 'alembic upgrade head' if the application is newer than the backup"
