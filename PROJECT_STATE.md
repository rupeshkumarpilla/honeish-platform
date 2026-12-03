# HONEISH — project state (resume here)

> **Platform decision (owner, in chat, 2026-12-03): option B.** This Next.js monorepo becomes the HONEISH platform.
> It replaces the live Vite site only after matching its Lighthouse scores and passing the carried-over tests. It will be
> moved into the existing GitHub repo `rupeshkumarpilla/Website-for-testing-` on a new branch (needs approval for each
> git operation there). The original repo's own roadmap (option A) is superseded; its session should not continue M1.

_Updated 2026-12-03 (e-commerce)._ New monorepo in this folder. The previous project at `~/AI-Developer/Projects/Website-for-testing-` is untouched and serves as the backup of the old implementation (its git history, GitHub Pages deployment and assets are intact). Valuable content was migrated: 8 draft journal articles (as drafts, with sources), flavour/format catalogue (25 concept configurations), hero renders, brand logo files (`assets/brand-archive`).

## Done and verified (2026-12-03)
- API (FastAPI/Postgres): 45-table schema + Alembic, public/admin/connector routers, workflows, audit chain, DAM, CRM, support, careers, marketing (inactive promotions/loyalty), analytics + BI, settings with locked business switches. 40 mocked tests + 3 live ERPNext tests pass; ruff clean; `alembic check` no drift; pip-audit 0.
- ERPNext: integration role/user created (least privilege), roles synced, connector cycle verified live; live tests create/remove HONEISH-TEST records only.
- Web (Next.js 16): all pages incl. 6 mandatory, 3D home scroll story, product viewer, showroom, QR batch lookup, enquiry basket, support tracking, legal drafts, sitemap/robots/structured data. Admin at `/admin`. Playwright 46 e2e (desktop + mobile, axe WCAG 2.2 AA) pass; lint/typecheck/unit pass; npm audit 0; first-load JS 180 KB gz.
- Blender: 5 concept models (.blend + GLB + lite LOD, meshopt) + 17 renders.
- Infra: Dockerfiles (built and smoke-tested), full-stack compose, k8s kustomize (staging/production render), CI workflow (not pushed), backup/verify/restore scripts (backup + restore drill passed), gitleaks clean.

## Option B progress (2026-12-03)
- Navigation: 4 grouped menus (Honey, Our Story, For Business, Help) + one Enquire action with list count; disclosure menus with Escape/outside-click; grouped mobile menu.
- 3D deferred: static render first; WebGL starts after load+idle on capable desktops or on first interaction; product viewer on idle or "Turn in 3D". Mobile Lighthouse: home 66→95–96, product 57→96, TBT 8.3 s→40–90 ms; accessibility 100; SEO deduction only from the intentional non-production noindex.
- New Flavour Discovery page (/en/flavours): picker, per-format concept renders, comparison table, "Ask about" prefilled contact.
- Old-site URLs (incl. /Website-for-testing-/ prefix) 308-redirect to new pages (unit + e2e tested).
- Tests: 52 e2e (desktop+mobile, axe), 19 unit, API 40 mocked + 3 live; types/lint clean; home JS 181 KB gz.

## E-commerce transformation (2026-12-03) — demo environment working end to end
- Shop: accounts (verify/reset/profile/addresses/wishlist/deletion), cart, coupons, checkout (idempotent), simulated payments (exactly-once webhooks), order tracking, cancel/return, invoice PDF. Commerce is off by default (`HONEISH_COMMERCE_ENABLED`).
- Admin: Orders/fulfilment, refunds, returns, Customers, Inventory, Sales, Coupons, Customer messages, Settings → Commerce; new capabilities/roles.
- ERPNext: isolated demo site `demo.honeish.localhost` (127.0.0.1:8081), company HONEISH DEMO COMPANY; dev API `.env` now points there (old settings in `data/secrets/api-env-frontend-site.bak`). The real `frontend` site is untouched.
- Demo data: 90 days on both sides (`docs/DEMO_DATA_CATALOGUE.md`), removable with `app.cli demo-reset`.
- Tests: API 56 passed (+3 live skipped); e2e 62 passed; unit 19. Docs: `docs/ECOMMERCE_ROADMAP.md`, `ERPNext_IMPLEMENTATION.md`, `DATA_OWNERSHIP.md`, `INTEGRATION_ARCHITECTURE.md`, `ADMIN_PANEL_FEATURES.md`, `DEMO_DATA_CATALOGUE.md`, `TESTING_REPORT.md`, `SECURITY_REVIEW.md`, `DEPLOYMENT_READINESS.md`.
- Not committed yet (needs approval).

## Visual refinement + admin BI (2026-12-03) — not committed
- Honeycomb/scroll bug fixed at the root (two grids moving at different speeds + uncovered strip in the home film); regression e2e at 3 viewports. `docs/VISUAL_MOTION_AUDIT.md`.
- Golden botanical identity as central tokens (gold #E5AD32, forest #263D30, deep green #172B23, ivory #F5EEDF, earth #49382D) across site and admin; two accessibility adjustments documented in `docs/DESIGN_SYSTEM.md`.
- Admin "Business overview": KPIs with period comparison, 20+ drill-down SVG charts with data tables, needs-attention panel, system health, staff activity, presets, CSV export, print, widget customisation, global search, order URL filters, saved filters and bulk actions. Metric sources in `docs/ADMIN_ANALYTICS.md`; payables/expenses/profit/cash flow shown as unavailable (not synced).
- Tests: API 58 (+3 live skipped), e2e 67 (+1 skip), unit 19; Lighthouse home 92–94 / a11y 100 (`docs/PERFORMANCE_REPORT.md`).
- Docker restarted during the session; containers were started again with `docker start` (none recreated). `backend-db-1` (not this project) was left stopped.

## Empty states (2026-12-03, from the design department exercise) — not committed
- Shared `EmptyState` (cart, checkout, account orders/wishlist): live region, focus to heading after the last Remove, flavour links from the live catalogue, wishlist link for signed-in users, `empty_state_click` tracking; proportionate cart page head.
- `GET /v1/shop/session` returns the customer or null (no 401 console errors for guests); `/me` unchanged.
- Specs: `~/.claude/design/tests/2026-12-03-empty-cart/`. Copy line "Explore the collection to find a flavour and format for you." is neutral placeholder copy for the owner to confirm.

## SnapCard-led redesign (2026-12-03) — not committed
- SnapCard is the hero product (owner facts: 12 g card that breaks in half, box of 15, tagline "Nature's Promise"; Bee Earth reference/slogans never used). Original gold artwork, procedural Blender model (`assets/3d/scripts/snapcard.py`, `assets/3d/source/snapcard.blend`, `assets/3d/export/snapcard.glb`), 166 renders.
- Home: Taste-dealt product hero, film with break sequence + SnapCard flavours, word-highlight statement, B2B counter band (picture-develops), close section. Catalogue: SnapCard family first (5 products). Small-phone header fixed (Menu button was off-screen at 360/390).
- Docs: `docs/HONEISH_DESIGN_DIRECTION.md`, `DESIGN_REFERENCE_RESEARCH.md`, `DESIGN_SKILL_VERIFICATION.md`, `VISUAL_QA_REPORT.md`; performance/testing/design-system updated. Tests: API 59 (+3 skipped), e2e 75 (+1 skipped), unit 19.

## Next (option B)
1. LCP 2.7–3.1 s (simulated mobile) vs 2.5 s target: investigate render delay on the hero render and text.
2. Move this monorepo into `rupeshkumarpilla/Website-for-testing-` on a new branch (approval per git step); tell the original repo's session its option-A roadmap is superseded.
3. Firefox/WebKit e2e (needs approval to download Playwright browsers), visual-regression snapshots.
4. Hosting choice for one small server (API + web + Postgres) and staging; then the release checklist.

## Waiting on the business (placeholders in place)
Legal company details (name, GSTIN, PAN, address, bank), GST rates/HSN, payment gateway + email provider choice, shipping partner, Flavour names/recipes, ingredients, nutrition, dimensions, prices, SKUs/Item codes, certifications/lab reports, contact details, grievance officer, FSSAI number, legal review of drafts in Admin → Content (legal), company history/sourcing, job openings, operating countries, notification architecture, Telugu/Hindi translations, whether the new design/logo is approved, git repository choice for this folder.

## Not built yet / next
Search Console + competitor monitoring integrations (need accounts), visual-regression snapshots, video transcoding (no ffmpeg in images), per-locale translated UI strings, product photography pipeline once real packaging exists.

## Run
See `docs/setup.md`. Local admin: `admin@honeish.local`, password in `data/secrets/break-glass-admin.txt`.
