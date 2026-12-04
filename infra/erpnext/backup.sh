#!/usr/bin/env bash
# ERPNext backup for the local frappe_docker bench: database + public/private files + site config for each site,
# copied out of the container, integrity-checked and checksummed. Read-only for ERPNext data (bench backup = mysqldump).
#
# Usage:  infra/erpnext/backup.sh [site ...]          (default: frontend demo.honeish.localhost)
# Env:    ERP_CONTAINER (default frappe_docker-backend-1), KEEP (host copies to keep per site, default 14)
# Output: data/secrets/backups/erpnext/<stamp>/<site>/ + SHA256SUMS   (git-ignored; contains the site's DB credentials)
# Restore (only with owner approval): bench --site <site> restore <db.sql.gz> --with-public-files <files.tar>
#         --with-private-files <private-files.tar>   then put the encryption_key from the config backup back.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
C="${ERP_CONTAINER:-frappe_docker-backend-1}"
KEEP="${KEEP:-14}"
BENCH=/home/frappe/frappe-bench
SITES=("$@"); [ ${#SITES[@]} -eq 0 ] && SITES=(frontend demo.honeish.localhost)
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DEST_ROOT="$ROOT/data/secrets/backups/erpnext"
umask 077

fail() { echo "FAIL: $*" >&2; exit 1; }
docker inspect -f '{{.State.Running}}' "$C" 2>/dev/null | grep -q true || fail "container $C is not running"

for site in "${SITES[@]}"; do
  echo "== $site"
  docker exec "$C" bash -lc "cd $BENCH && bench --site '$site' backup --with-files" >/dev/null \
    || fail "bench backup failed for $site"
  # newest set written by that run (bench names files <timestamp>-<site_with_underscores>-*)
  prefix="$(docker exec "$C" bash -lc "ls -1t $BENCH/sites/'$site'/private/backups/*-database.sql.gz | head -1")"
  prefix="${prefix%-database.sql.gz}"
  out="$DEST_ROOT/$STAMP/$site"; mkdir -p "$out"
  for part in database.sql.gz files.tar private-files.tar site_config_backup.json; do
    docker cp "$C:$prefix-$part" "$out/$part" >/dev/null || fail "missing $part for $site"
  done

  # integrity checks
  gzip -t "$out/database.sql.gz" || fail "$site: database archive is corrupt"
  list="$(gzip -dc "$out/database.sql.gz" | grep '^CREATE TABLE' || true)"
  tables="$(printf '%s\n' "$list" | grep -c . || true)"
  [ "$tables" -gt 100 ] || fail "$site: only $tables tables in dump"
  for t in tabCompany tabCustomer tabUser tabItem; do
    printf '%s\n' "$list" | grep -F "\`$t\`" >/dev/null || fail "$site: table $t missing from dump"
  done
  tar -tf "$out/files.tar" >/dev/null && tar -tf "$out/private-files.tar" >/dev/null || fail "$site: file archive unreadable"
  python3 -c "import json,sys; d=json.load(open(sys.argv[1])); assert 'db_name' in d and 'encryption_key' in d" \
    "$out/site_config_backup.json" || fail "$site: config backup incomplete"
  (cd "$out" && shasum -a 256 database.sql.gz files.tar private-files.tar site_config_backup.json > SHA256SUMS)
  echo "   ok: $tables tables, $(du -sh "$out" | cut -f1) -> ${out#$ROOT/}"
done

# keep the newest $KEEP backup runs on the host
prune() {  # keep the newest $2 run folders (names are UTC stamps, so they sort by time) under $1
  local dirs=() d
  for d in "$1"/2*/; do [ -d "$d" ] && dirs+=("$d"); done
  local n=${#dirs[@]}
  if [ "$n" -gt "$2" ]; then for d in "${dirs[@]:0:n-$2}"; do rm -rf "$d"; done; fi
}
prune "$DEST_ROOT" "$KEEP"
chmod -R go-rwx "$DEST_ROOT"
echo "done: $STAMP"
