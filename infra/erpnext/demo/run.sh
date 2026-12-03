#!/usr/bin/env bash
# Runs a demo script inside the bench, ONLY against the isolated demo site. Usage: run.sh <script.py> [KEY=VALUE ...]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"
C="${ERP_CONTAINER:-frappe_docker-backend-1}"; SITE="demo.honeish.localhost"; S="$1"; shift || true
docker cp "$HERE/$S" "$C:/tmp/honeish_demo_script.py"
envs=(); for kv in "$@"; do envs+=(-e "$kv"); done
docker exec "${envs[@]+"${envs[@]}"}" "$C" bash -lc "cd /home/frappe/frappe-bench && printf 'exec(open(\"/tmp/honeish_demo_script.py\").read(), {\"__name__\": \"__honeish__\"})\n' | bench --site $SITE console 2>&1" \
  | grep -E "HONEISH_|Error|Traceback|line [0-9]+|Exception" | sed -E "s/^In \[[0-9]+\]: //" | head -40
docker exec -u root "$C" rm -f /tmp/honeish_demo_script.py
