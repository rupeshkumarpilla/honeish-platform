#!/bin/sh
# Verifies a backup set and proves it restores: checksums, then a full restore into a throwaway database.
# Usage: ops/verify.sh <backup-dir> <admin-database-url>   (admin URL must allow CREATE DATABASE)
set -eu
DIR="$1"; ADMIN=$(printf '%s' "$2" | sed 's#postgresql+psycopg://#postgresql://#')
( cd "$DIR" && sha256sum -c SHA256SUMS )
TMPDB="honeish_restore_check_$(date +%s)"
psql "$ADMIN" -qc "CREATE DATABASE $TMPDB"
TARGET=$(printf '%s' "$ADMIN" | sed "s#/[^/?]*\(?.*\)\{0,1\}\$#/$TMPDB#")
trap 'psql "$ADMIN" -qc "DROP DATABASE IF EXISTS $TMPDB" >/dev/null' EXIT
pg_restore --no-owner --exit-on-error --dbname="$TARGET" "$DIR/db.dump"
for t in alembic_version product content_entry audit_log enquiry; do
  printf '%s rows: ' "$t"; psql "$TARGET" -tAc "SELECT count(*) FROM $t"
done
echo "restore check ok"
