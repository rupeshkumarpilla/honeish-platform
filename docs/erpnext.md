# ERPNext integration

Local instance: frappe_docker `pwd.yml`, image `honeish/erpnext:v16.60.0-ic16.11.3` (Frappe 16.60.2, ERPNext 16.60.0,
India Compliance 16.11.3; built from `infra/erpnext/apps.json` with frappe_docker `images/layered/Containerfile`, see
PROJECT_STATE.md for the command). India Compliance is installed on `frontend` only. Real books: site `frontend`, http://127.0.0.1:8080,
company "Honeish" (abbr HNH). Demo: site `demo.honeish.localhost`, http://127.0.0.1:8081, company "HONEISH DEMO COMPANY".

## Target: demo or real books (`services/api/.env`)

| Setting | Demo site | Real company (all required, else the connector refuses to start) |
| --- | --- | --- |
| `HONEISH_ERP_IS_DEMO` | `true` | `false` |
| `HONEISH_ERP_COMPANY` / `_COMPANY_ABBR` | HONEISH DEMO COMPANY / HDEMO | Honeish / HNH |
| `HONEISH_ERP_TAX_TEMPLATE` | — (one synthetic DEMO 5 % line) | GST Sales Taxes and Charges Template |
| `HONEISH_ERP_SHIPPING_ACCOUNT`, `_WAREHOUSE`, `_MODE_OF_PAYMENT` | DEMO defaults | real account / warehouse / mode |
| `HONEISH_ERP_PRICE_LIST_RETAIL` / `_WHOLESALE` | Standard Selling / DEMO Wholesale | real price lists |
| `HONEISH_ERP_CUSTOMER_GROUP_RETAIL` / `_WHOLESALE` | DEMO Retail / DEMO Wholesale | real customer groups |

The website currently targets the **real books** (company Honeish). Against the real books the connector never sends demo records or records with test addresses (`example.com/.org/.net`,
`*.test`, `*.local`, …); they are acknowledged as skipped. Tests that talk to a live ERPNext run only with
`HONEISH_ERP_IS_DEMO=true` (API live tests also need `HONEISH_ERP_LIVE_TESTS=1`; the browser test's connector runs with
`--require-demo`).

## One-time setup (idempotent)

```bash
infra/erpnext/setup.sh
```
Creates the `HONEISH *` roles, a least-privilege **HONEISH Integration** role (read: Item, Item Price, Batch, Quality Inspection, Bin, Sales Invoice/Order, Purchase Order, Work Order, Customer, User roles; read/write/create: Lead, Opportunity, Issue — no delete) and the API-only user `honeish-integration@example.com`. Keys are written to `data/secrets/erpnext-integration.json` (mode 600). Put them in `services/api/.env` as `HONEISH_ERP_API_KEY` / `HONEISH_ERP_API_SECRET`, plus a shared `HONEISH_CONNECTOR_KEY`.

## Granting staff access

In ERPNext, give a user one of: HONEISH Administrator, Content Editor, Content Publisher, Sales, Support, Quality, Marketing, HR, Catalogue, Analyst (or Accounts Manager for finance BI). The next connector cycle creates/updates the HONEISH staff record (disabled users are deactivated). Then set their password: `uv run python -m app.cli set-password user@domain` (stdin). Mapping of roles to capabilities: Admin → Settings → Role mapping.

## Sync behaviour

| Direction | Doctypes | Rule |
| --- | --- | --- |
| ERPNext → site | Item, Item Price, Batch, Quality Inspection (submitted), Bin, Sales Invoice/Order, Purchase Order, Work Order, Customer, Lead status, User roles | Cursor on `modified`, paginated, idempotent upserts |
| Site → ERPNext | Lead (+ Opportunity with items when products are linked to Item codes), Issue | Transactional outbox, existing ERPNext name first, else de-duplicate by email / ticket reference; retries with exponential backoff, dead-letter after 8 attempts, retry button in Admin → ERPNext sync |
| Conflicts | Price change after approval → approval revoked; Lead marked Converted / Do Not Contact in ERPNext → ERPNext wins; same-email leads → linked, not duplicated | Logged in `sync_conflict` |

Link a website product to ERPNext by entering the Item code in Admin → Products. Map price lists to regions with the `price_lists` setting (default: Standard Selling → IN retail).

## Tests

Mocked: `uv run pytest tests/test_sync.py`. Live (demo site only): `HONEISH_ERP_LIVE_TESTS=1 HONEISH_ERP_IS_DEMO=true uv run pytest -m live_erp` — writes only `honeish-test-*@example.com` Leads/Issues and deletes them via `infra/erpnext/cleanup_test_data.sh`.
