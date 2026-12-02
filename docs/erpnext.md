# ERPNext integration

Local instance: frappe_docker `pwd.yml`, ERPNext 16.60 / Frappe 16.60, site `frontend`, http://127.0.0.1:8080, company "Honeiesh" (existing record; spelling left unchanged — confirm with the business).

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

Mocked: `uv run pytest tests/test_sync.py`. Live: `HONEISH_ERP_LIVE_TESTS=1 uv run pytest -m live_erp` — writes only `honeish-test-*@example.com` Leads/Issues and deletes them via `infra/erpnext/cleanup_test_data.sh`.
