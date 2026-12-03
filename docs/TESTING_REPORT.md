# Testing report — 2026-12-03 (updated after the visual/BI phase)

Local stack: API (FastAPI) on :8000, web (Next.js) on :3000, Postgres 17, demo ERPNext site on :8081.

| Suite | Result | Command |
|---|---|---|
| API unit/integration (pytest) | **59 passed, 3 skipped** (catalogue count updated for SnapCard; +1 guest session endpoint; +2 analytics: figures reconcile with orders; capability trimming) (live-ERPNext tests skip unless `HONEISH_ERP_LIVE_TESTS=1`) — includes 15 new commerce tests | `cd services/api && uv run pytest` |
| Lint / migrations | ruff clean; `alembic check`: no drift | `uv run ruff check app tests`; `uv run alembic check` |
| Web e2e (Playwright, desktop + Pixel 7, axe WCAG 2.2 AA) | **75 passed, 1 skipped** (pre-existing skip) — adds SnapCard hero/film/menu/catalogue/turntable/statement/counter tests and reduced-motion moments, and empty states (shared component, flavour links, focus after last Remove, no guest 401 noise, axe), and honeycomb/scroll regression at 3 viewports, reduced motion, long pages, executive dashboard (presets, drill-down, export, data tables, search, console-error check) | `cd apps/web && npx playwright test` |
| Web unit (Vitest) | 19 passed | `npx vitest run` |
| Types / lint / build | `tsc` clean; eslint 0 errors; `next build` compiles | — |
| npm audit (prod deps) | 0 vulnerabilities | `npm audit --omit=dev` |

## Workflows covered
| Workflow | Where |
|---|---|
| Register → verify email → sign in; unverified sign-in blocked; verify link single-use | pytest, e2e |
| Duplicate registration does not reveal accounts | pytest |
| Password reset | pytest |
| Profile update, sign out | e2e |
| Address book (add) and checkout with a saved address | e2e |
| Wishlist save and list | e2e |
| Guest cart → coupon → checkout → simulated payment → confirmation | e2e (desktop + mobile) |
| Cart totals (subtotal, shipping, free-shipping threshold, tax) | pytest |
| Coupons: percent, free shipping, expired, wrong customer type, per-customer limit, usage count | pytest, e2e |
| Stock limits in cart and at checkout; open orders hold stock | pytest |
| Checkout idempotency and "total changed" protection | pytest |
| Payment failure → retry → paid | pytest, e2e |
| Webhook signature check and exactly-once replay | pytest |
| Capture after cancellation → automatic refund | pytest |
| Customer cancels unpaid order | e2e |
| Customer cannot open another customer's order; wrong guest token → 404 | pytest |
| Admin: invalid transition, carrier required, stale version, pack → ship → deliver | pytest, e2e |
| Refund: permission, re-auth, idempotency, cap; partial-refund status | pytest |
| Return request after delivery | e2e |
| Account deletion anonymises orders | pytest |
| ERPNext: order → Sales Order, Sales Invoice, Payment Entry, invoice PDF; ship → Delivery Note | e2e (live demo site) + manual smoke |
| ERPNext: unpaid cancel → SO cancelled; paid cancel → SO closed + credit note + refund payment | manual smoke on live demo site |
| ERPNext: replay of a dead-lettered event; no duplicates on retry | manual (admin retry endpoint) |
| Admin commerce screens render without errors; order drawer; sales KPIs | e2e |
| Accessibility (axe) on cart, checkout, confirmation, register, profile + all public pages | e2e |

## Visual/BI phase findings fixed
- Honeycomb: doubled grid + uncovered strip in the home film (root cause in `VISUAL_MOTION_AUDIT.md`); regression test proven to fail on the old CSS.
- Analytics: Postgres grouping failed when the time bucket used bind parameters (now validated literals); stock rows without a warehouse crashed the inventory block; duplicate React key in a chart table.
- e2e: local rate-limit counters now reset by `e2e/global-setup.ts` (localhost only) — the limits themselves are unchanged.

## Bugs found and fixed during testing
- Shop router was not registered (404 on all shop routes).
- `FOR UPDATE` on eager-joined queries failed in Postgres (token, order, payment locks) — locks now scoped to the table.
- `payment.status` too short for `partially_refunded` (migration 0003).
- Free shipping returned `0` instead of `0.00`.
- Ship action dropped the tracking number (key mismatch).
- Connector: invoice upload blocked by the content-type guard; one failing event aborted the whole batch; `method()` argument clash broke cancellations; Delivery Note needed Serial-and-Batch-Bundle permission; invoiced cancellations left Sales Orders open (now closed); Opportunity items lacked a rate.
- Account deletion did not anonymise orders as promised.

## Not covered yet
Firefox/WebKit (browser download needs approval), visual-regression snapshots, load testing, a real payment gateway sandbox, real email delivery.
