# Deployment readiness — commerce (2026-12-03)

Verdict: **ready for a staging environment with demo data; not ready for live selling.** Live selling is blocked on business
inputs and approvals, not on code. How to deploy: `docs/deployment.md`.

| Area | Status | Notes |
|---|---|---|
| Code quality | ✅ | Tests green (`TESTING_REPORT.md`), lint/types clean, build compiles, 0 npm vulnerabilities |
| Database | ✅ | Migrations 0001–0003, additive; `alembic check` clean. Run `alembic upgrade head` before rollout |
| Configuration | ✅ / ⚠ | New env: `HONEISH_COMMERCE_ENABLED`, `HONEISH_PAYMENT_PROVIDER` (default `simulated`), `HONEISH_ERP_COMPANY`, `HONEISH_ERP_COMPANY_ABBR`, `HONEISH_RAZORPAY_*` (unset). Commerce is **off by default**; turn it on per environment |
| Connector worker | ✅ | Run `python -m app.erp.connector` as a long-running process (interval 60 s) next to the API |
| ERPNext | ⚠ | Demo site only. Production needs the real company (owner's legal details), real items/prices/stock, tax templates, a new integration key |
| Payments | ⛔ | Simulated only. A real gateway needs your approval, sandbox keys, webhook secret, then live keys |
| Email | ⛔ | Dev mailbox only (nothing sent). Choose a provider |
| Tax/invoices | ⛔ | Synthetic 5 % rate. Needs confirmed GST setup and invoice format |
| Legal | ⛔ | Terms of sale, refund/returns/shipping policies are drafts awaiting review |
| Security | ⚠ | See `SECURITY_REVIEW.md` open items (pen test, staff MFA, retention) |
| Monitoring | ✅ / ⚠ | Admin sync health, dead letters, audit log; add uptime/alerting on the host |
| Demo data | ✅ | Identifiable and removable (`DEMO_DATA_CATALOGUE.md`); never load it into production |

## Go-live checklist (each step needs your approval)
1. Provide legal/tax details → create the real ERPNext company and items; confirm prices.
2. Choose payment gateway and email provider → sandbox test → live keys.
3. Approve legal pages.
4. Deploy staging (no demo data in production) → run the e2e suite against staging.
5. Switch `HONEISH_COMMERCE_ENABLED=true` in production; monitor first orders and the sync.
