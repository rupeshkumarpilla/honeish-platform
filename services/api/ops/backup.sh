#!/bin/sh
# HONEISH backup: database (pg_dump custom format) + media storage + SHA-256 manifest. Optional upload to S3-compatible
# storage (BACKUP_S3_BUCKET). Usage: BACKUP_DIR=... STORAGE_DIR=... HONEISH_DATABASE_URL=... ops/backup.sh
set -eu
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT="${BACKUP_DIR:-./backups}/$STAMP"
KEEP_DAYS="${BACKUP_KEEP_DAYS:-14}"
PGURL=$(printf '%s' "${HONEISH_DATABASE_URL:?missing}" | sed 's#postgresql+psycopg://#postgresql://#')
mkdir -p "$OUT"
pg_dump --format=custom --no-owner --no-privileges --dbname="$PGURL" --file="$OUT/db.dump"
if [ -d "${STORAGE_DIR:-}" ]; then tar -C "$STORAGE_DIR" -czf "$OUT/storage.tar.gz" .; fi
( cd "$OUT" && sha256sum ./* > SHA256SUMS )
printf '{"created":"%s","format":"pg_dump-custom","db_bytes":%s}\n' "$STAMP" "$(wc -c < "$OUT/db.dump" | tr -d ' ')" > "$OUT/manifest.json"
# integrity check right away: checksums + the dump's table of contents must be readable
( cd "$OUT" && sha256sum -c SHA256SUMS >/dev/null ) && pg_restore --list "$OUT/db.dump" >/dev/null
if [ -n "${BACKUP_S3_BUCKET:-}" ]; then python -m app.ops_upload "$OUT" "$BACKUP_S3_BUCKET" "$STAMP"; fi
find "${BACKUP_DIR:-./backups}" -mindepth 1 -maxdepth 1 -type d -mtime +"$KEEP_DAYS" -exec rm -rf {} +
echo "backup ok: $OUT"
