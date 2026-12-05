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

## Phase 0 safety (2026-12-04) — not committed
- ERPNext backups: first full backups of `frontend` and `demo.honeish.localhost` taken and verified (integrity checks + restore
  into a throwaway MariaDB, counts matched live). Repeat with `infra/erpnext/backup.sh`; not scheduled, no off-site copy yet.
- Blender MCP telemetry: `BLENDER_MCP_DISABLE_TELEMETRY=true` added to the desktop app's Blender server (config backed up in
  `~/.claude/backups/`); effective after the Claude app restarts.
- ERPNext port 8080 bound to 127.0.0.1 (`~/frappe_docker/pwd.yml` line 136, backup `pwd.yml.bak-*` beside it; only
  `frappe_docker-frontend-1` recreated). LAN access refused, local and demo (8081) verified.
- ECC command logs (`~/.claude/bash-commands.log`, `cost-tracker.log`, full shell commands) kept, restricted to owner (600).
- Git remote `origin` = private `github.com/rupeshkumarpilla/honeish-platform` (empty). Nothing pushed; history scanned
  (secret patterns + known secret values: 0 hits). First push needs owner approval.
- Shop e2e tests leave `DEMO E2E …` customers/orders on the demo ERPNext site (not removed by `purge-test-data`).

## GitHub Pages preview (2026-12-05) — live
- Public repo `rupeshkumarpilla/honeish-platform` (owner chose public). Static snapshot of the public pages at
  https://rupeshkumarpilla.github.io/honeish-platform/ from the `gh-pages` branch.
- Rebuild/publish: API running → `cd apps/web && node scripts/build-pages.mjs` (writes `dist-pages/`, git-ignored) →
  push `dist-pages` as `gh-pages`. Static mode (`lib/site-mode.ts`): ordering, accounts, admin, enquiry and forms show a
  preview notice; set `NEXT_PUBLIC_CONTACT_EMAIL` at build time to add a mailto (not set: no address invented).
- Demo cart (owner, 2026-12-05): on the preview, Add to cart, Save to wishlist, the header cart count and `/en/cart`
  work from `localStorage` only (`lib/demo-cart.ts`, `components/shop/DemoCart.tsx`); labelled as a demo, stock not
  shown, max 20 per line, checkout disabled, nothing is sent. Prices are the site's existing ones (awaiting owner
  confirmation). The live server shop is unchanged.
- Verified live: 24 page checks (1440/390) clean, 1294 internal links resolve, scroll story works, Lighthouse
  home 94 / collection 100 / story 97 performance, 100 accessibility, best practices and SEO.

## Real ERPNext switch — step 1 of 4 done (2026-12-04), not committed
- Plan approved: (1) website preparation ✅ (2) India Compliance ✅ (2026-12-04)
  (3) company setup from owner-provided facts (4) switch: backups, `demo-reset` on the website, point `.env` to `frontend`,
  read-only sync first. Owner chose: remove demo data from the website; install India Compliance.
- Done: connector names come from settings (demo profile vs real profile, real refuses incomplete config); demo/test-address
  records are never sent to the real books; live ERP tests locked to the demo site (`--require-demo`). `.env` now has
  `HONEISH_ERP_IS_DEMO=true`. API 63 passed / 3 skipped, e2e 72 passed / 1 skipped, unit 19, ruff/tsc clean.
- Step 2 detail: image `honeish/erpnext:v16.60.0-ic16.11.3` built with
  `docker build --build-arg FRAPPE_PATH=https://github.com/frappe/frappe --build-arg FRAPPE_BRANCH=v16.60.2 --secret
  id=apps_json,src=infra/erpnext/apps.json --tag honeish/erpnext:v16.60.0-ic16.11.3 --file images/layered/Containerfile .`
  (in ~/frappe_docker). backend/websocket/queues/scheduler/frontend + `honeish-erp-demo-web` run it; `sites/apps.txt` lists
  india_compliance (old copy `apps.txt.bak`). Installed on `frontend` only: 4 GST templates created (Output GST In-state /
  Out-state / RCM In-state / RCM Out-state - HNH). Pre-switch backups: `data/secrets/backups/erpnext/20261203T211601Z`.
  Rollback: `~/frappe_docker/pwd.yml.bak-*`, demo web on `frappe/erpnext:v16.60.0`, restore `frontend` DB backup.
- Step 3 started (owner choices, 2026-12-04): in `frontend` created price list Wholesale, modes of payment UPI and Online
  Gateway (no account linked until the owner adds the bank account), item groups Honey → SnapCard / Glass Jars / Honey Sticks
  / Portion Packs. Agreed: retail = Individual, business = Commercial, retail list Standard Selling, ship from Finished Goods
  - HNH, batches + expiry tracked per item. All four formats will be sold. Fill-in sheets: `data/owner-input/` (git-ignored).
- Steps 3+4 DONE with labelled placeholders (owner request 2026-12-04): **the website now uses the real books** (`frontend`,
  company Honeish). Script `infra/erpnext/setup_honeish_placeholders.py` (idempotent): batch/serial activated, PLACEHOLDER
  company address (state Telangana / PIN 500001 = placeholders), 30 items `HNH-<FMT>-<FLV>-<PACK>` from the website catalogue
  (HSN 04090000 + GST 5 % + shelf life 730 d + 1 L weight 1400 g = placeholders), 50 Item Prices = the website's prices
  (SnapCard has no website price → none), integration role got the demo site's commerce permissions. Not invented: GSTIN,
  PAN, bank, opening stock/valuation (company stays GST "Unregistered": orders carry no GST; payments post to Cash).
- Website side: backups `data/secrets/backups/website/20261203T222657Z` (DB + old `.env`) and ERPNext `20261203T222546Z`;
  `demo-reset` + `demo-unmap`; ERP mirror/cursors cleared; products mapped to HNH codes (`data/owner-input/
  honeish-item-mapping.json`); `price_lists` = Standard Selling/Wholesale; 50 pulled prices approved (all equal to the old
  website prices, audited); checkout tax 0 % "registration pending" (was demo 5 %); product page says "+ tax, if
  applicable". `.env` → real profile. Dry-run order/invoice/payment in a rolled-back transaction OK.
- Verified: connector cycle on real books clean; 15 e2e test events skipped by the safeguard, real books still 0
  customers/leads/issues/orders. API 63 passed/3 skipped; e2e 60 passed/13 skipped (12 need the demo target: shop buying
  needs stock, admin drill-down needs demo orders — run them by restoring the demo `.env` from the website backup);
  unit 19.
- Products can't be bought until opening stock exists in ERPNext (owner to add stock + valuation).
- Waiting on owner: legal name, GSTIN/PAN/state, addresses, invoice contact, products (SKU, HSN, GST rate, prices),
  payment modes, ERPNext users/roles, opening stock, fiscal-year confirmation. Bank account: owner enters it.

## Labelled glass jar on the website (2026-12-04) — not committed
- Owner's glass jar FBX (`~/Downloads/honeyjfbx.fbx`) + clear sticker: cream text (HONEISH, flavour, HONEY), sparkling
  gold-foil flowers and plants only (owner). Art `assets/3d/jar-label/label.html` → `export.mjs`; build/hero/lineup
  `assets/3d/scripts/jar_label.py`; turntables via the blender-agent-skills plugin (`skill_turntables.py`: studio rig,
  Khronos PBR Neutral, GPU/Metal). Source `assets/3d/source/jar-labelled.blend` (90 mm render scale, not a product size).
- Asset QA (plugin `qa_check`, eps 0.3 mm): passes after fixing lid/neck and honey/glass coplanar faces. Accepted: label
  UV-seam duplicate verts.
- Site: hero, flavour showcase, tiles, turntables (5×16), lineup replaced; 240 unused story jar frames + formats-trio
  removed (in git history). Renders 12 MB → 6.3 MB. Turntable loop now sleeps when idle/off-screen. Headline tracking,
  flavour-section spacing, duplicate size labels and mobile tile labels fixed.
- Verified: typecheck, lint, 19 unit, e2e public+background 51 passed / 1 skipped; screenshots desktop + mobile.

## Honey sticks + portion packs in the clear-and-gold look (2026-12-04) — not committed
- `assets/3d/scripts/formats_label.py` builds a clear tube with 20 glossy honey sticks + gold lid beside it, and a clear box
  with gold split-lid flaps + 30 clear cups (5x2x3) with gold foil tops (counts from the catalogue; sizes illustrative).
  Sticker: `assets/3d/jar-label/tex-round-black` (label.html `?ink=black`: black bold text, owner's request in the logo
  session; sparkling gold flowers/plants only). Sources `assets/3d/source/{stick-tube,portion-box}-labelled.blend`.
- Plugin asset QA passes for both (tube lid floating was fixed by standing it beside the tube; label UV seam accepted).
- Site: every format has a front still `/renders/site/<model>/<model>-<flavour>.webp` (`stillOf` in lib/catalogue.ts) and a
  16-frame turntable (frame 00 = front); the 48-frame "story" path and its 96 images were removed. e2e turntable test now
  expects "view 1 of 16" first.
- The jar is being changed to a hexagonal jar with black text by the "HONEISH logo from owner's image" session.

## Realistic 250 g hex jar, five flavours (2026-12-05) — on the website
- `assets/3d/honeish-jar-250g/` (README there): renders, .blend and web .glb per flavour (original, ginger, lemon,
  cinnamon, cardamom), built by `assets/3d/scripts/hex_jar_250g.py`. Natural daylight scene (Poly Haven CC0), no
  reflections on the product (owner rule), honey colour measured against real amber.
- Label v4 "Three panels" (2026-12-05, replaced "Honey is the ink", whose split HO | NEI | SH name the owner rejected):
  front face = honeycomb-H emblem + the full word HONEISH as large as the face allows, flavour, veg mark, net weight;
  left face = ingredients, nutrition per 100 g, storage/infant advice; right face = FSSAI, manufacturer, batch/dates,
  MRP, customer care, barcode. Assumed (owner to confirm): flavoured-honey percentages, best before 24 months;
  licence/address/phone/email/MRP/barcode are X-ed placeholders; nutrition = typical published honey values.
- Home page: the "One drop" dipper/drop/splash scroll story (SplashScroll) and its 26 images removed (owner: makes no
  sense); hero-pour.webp removed. Home = hero, flavour showcase, collection, Look closer, footer.
- Home flavour showcase: each flavour shows the jar with its ingredients (honeycomb, ginger, lemons, cinnamon quills,
  green cardamom), `flavour/scene-<f>.webp`, from `hex_jar_250g.py --ingredients <f>` (`jar_ingredients.py`; lemon and
  ginger = Poly Haven CC0 scans, the rest modelled). The jar no longer turns by itself (owner, 2026-12-05).
- Web images rebuilt with `assets/3d/scripts/jar_web_assets.py` from the cut-out renders (see jar README).
- On the website (live: commit 4c07610, GitHub Pages gh-pages bc36e4d, 2026-12-05): hero `hero-jar.webp`, flavour stills `jar/jar-<f>.webp`,
  16-frame turntables `spin/jar-<f>-NN.webp`, `lineup-flavours.webp`, all transparent cut-outs from
  `hex_jar_250g.py --cutout --no-props --square --lens 160 [--turns 16]` (table hidden from camera, still refracted;
  label back = plain ink). Label v4 checks: tsc, lint, unit 19/19, e2e 60 passed / 13 skipped, home 1440/390 clean.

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
