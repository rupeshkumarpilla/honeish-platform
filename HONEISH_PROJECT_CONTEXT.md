# HONEISH — project context

Premium honey brand platform (website + shop + admin + ERPNext integration), built in this monorepo.
- **Start here:** `PROJECT_STATE.md` (status, next steps, what waits on the owner). Working rules: `CLAUDE.md`.
- **Apps:** `apps/web` (Next.js 16 site, shop, `/admin`), `services/api` (FastAPI, Postgres, ERPNext connector).
- **ERPNext:** development uses the isolated demo site `demo.honeish.localhost` (127.0.0.1:8081, HONEISH DEMO COMPANY); the real site is untouched. `docs/ERPNext_IMPLEMENTATION.md`.
- **Identity:** golden botanical palette and tokens — `docs/DESIGN_SYSTEM.md`. Motion/background notes — `docs/VISUAL_MOTION_AUDIT.md`.
- **Data rules:** ownership `docs/DATA_OWNERSHIP.md`; demo data is synthetic, DEMO-labelled and removable — `docs/DEMO_DATA_CATALOGUE.md`.
- **Admin analytics:** metric definitions and sources — `docs/ADMIN_ANALYTICS.md`.
- **Quality:** `docs/TESTING_REPORT.md`, `docs/PERFORMANCE_REPORT.md`, `docs/SECURITY_REVIEW.md`, `docs/DEPLOYMENT_READINESS.md`.
- **Never** invent company facts, prices, certifications or legal details; no commits, pushes, deployments or production changes without the owner's approval.
