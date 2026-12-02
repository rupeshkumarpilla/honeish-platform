# Local setup

Prerequisites (already on the dev Mac): Docker, Node 26, uv, Blender 5.3, ERPNext via `~/frappe_docker` (pwd.yml).

```bash
docker compose -f infra/compose/compose.yaml up -d          # PostgreSQL on 127.0.0.1:5434
cd services/api && uv sync && uv run alembic upgrade head
uv run python -m app.cli seed                               # idempotent reference data + migrated drafts
uv run python -m app.cli create-admin admin@honeish.local "HONEISH Administrator" --generate   # once; password → data/secrets
uv run uvicorn app.main:app --port 8000 --no-proxy-headers  # API
uv run python -m app.worker                                 # scheduled publishing, retention
uv run python -m app.erp.connector                          # ERPNext sync (needs services/api/.env, see erpnext.md)
cd ../../apps/web && npm ci && npm run dev                  # http://localhost:3000, admin at /admin
```

ERPNext containers stop when Docker restarts. Start them without recreating:
`docker start frappe_docker-db-1 frappe_docker-redis-cache-1 frappe_docker-redis-queue-1 frappe_docker-backend-1 frappe_docker-queue-short-1 frappe_docker-queue-long-1`
(the frontend container recovers on its own).

## Tests

| Command | Covers |
| --- | --- |
| `cd services/api && uv run pytest` | API, auth, workflows, ERPNext sync with a mocked ERPNext |
| `HONEISH_ERP_LIVE_TESTS=1 uv run pytest -m live_erp` | Real local ERPNext (creates and removes HONEISH-TEST records only) |
| `cd apps/web && npm test && npm run lint && npm run typecheck` | Web unit tests and static checks |
| `npx playwright test` (stack running, prod build recommended) | E2E desktop + mobile, axe WCAG 2.2 AA, admin flows, 3D smoke |
| `uv run python -m app.cli purge-test-data` | Remove e2e records from the dev database afterwards |

## 3D models

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python assets/3d/scripts/build_models.py -- --out assets/3d
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python assets/3d/scripts/render_previews.py -- --out /tmp/renders --size 900 --samples 96
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python assets/3d/scripts/to_webp.py -- /tmp/renders apps/web/public/renders
cd apps/web && npm run models:optimize                      # meshopt-compressed GLBs → public/models
```
All models are concept presentations (`honeish_concept` extra on every root); see the contract at the top of `build_models.py`.
