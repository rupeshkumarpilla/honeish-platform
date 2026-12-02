#!/usr/bin/env bash
# Idempotent: creates HONEISH roles + least-privilege integration user in the local frappe_docker ERPNext,
# and writes the integration API key/secret to data/secrets/erpnext-integration.json (mode 600, git-ignored).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
C="${ERP_CONTAINER:-frappe_docker-backend-1}"; SITE="${ERP_SITE:-frontend}"
mkdir -p "$ROOT/data/secrets"
docker cp "$ROOT/infra/erpnext/setup_integration.py" "$C:/tmp/honeish_setup.py"
docker exec -e HONEISH_KEY_FILE=/tmp/honeish_keys.json "$C" bash -lc \
  "cd /home/frappe/frappe-bench && rm -f /tmp/honeish_keys.json && printf 'exec(open(\"/tmp/honeish_setup.py\").read())\n' | bench --site $SITE console" \
  | grep -E "HONEISH_SETUP_OK|Error|Traceback" || true
if docker exec "$C" test -s /tmp/honeish_keys.json; then
  umask 077; docker exec "$C" cat /tmp/honeish_keys.json > "$ROOT/data/secrets/erpnext-integration.json"
  docker exec -u root "$C" rm -f /tmp/honeish_keys.json /tmp/honeish_setup.py
  echo "API credentials written to data/secrets/erpnext-integration.json"
else
  docker exec -u root "$C" rm -f /tmp/honeish_setup.py; echo "Integration user already had keys (kept existing credentials)."
fi
