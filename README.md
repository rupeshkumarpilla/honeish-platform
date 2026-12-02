# HONEISH platform

Premium brand website with immersive 3D, a custom admin (CMS, CRM, support, DAM, quality/traceability, marketing,
analytics/BI) and a controlled two-way sync with ERPNext, which remains the operational source of truth.

| Path | What |
| --- | --- |
| `apps/web` | Next.js 16 site (public pages, 3D via three.js/R3F) and the admin at `/admin` |
| `services/api` | FastAPI + PostgreSQL API, background worker, ERPNext connector |
| `assets/3d` | Blender sources (`source/*.blend`), build/render scripts, GLB exports, renders |
| `infra` | Local compose, full-stack compose, Kubernetes (kustomize), ERPNext setup scripts |
| `docs` | Setup, architecture, ERPNext, deployment, backup & recovery |
| `data/` | Runtime data and local secrets — git-ignored, never commit |

Start here: [docs/setup.md](docs/setup.md). Current status and open decisions: [PROJECT_STATE.md](PROJECT_STATE.md).
