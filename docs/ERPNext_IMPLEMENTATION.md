# ERPNext implementation (demo)

**Isolation.** The existing ERPNext site `frontend` (company "Honeiesh", port 8080) is untouched. A separate site `demo.honeish.localhost` runs on the same bench and is served by its own entrance container `honeish-erp-demo-web` on **127.0.0.1:8081** (not exposed beyond localhost). No existing container, database or volume was stopped, recreated or reset.

Scripts (all refuse to run outside the demo site): `infra/erpnext/demo/run.sh <script.py>`
- `setup_demo_company.py` — idempotent company + masters + integration role/user.
- `seed_supply.py` — supply-side history (purchase orders, receipts, inspections, transfers).

## Company and masters (all synthetic, "DEMO")
| Area | Records |
|---|---|
| Company | HONEISH DEMO COMPANY (abbr HDEMO), India, INR, FY 2026-04-01 → 2027-03-31, standard chart of accounts. **Not the legal entity**; no GSTIN/PAN/address invented. |
| Items | 25 batch-tracked items `DEMO-{ORG,GIN,LEM,CIN,CAR}-{JAR-250G,JAR-500G,JAR-1L,STK-20,PCK-30}`; groups DEMO Honey → Glass Jars / Honey Sticks / Portion Packs |
| Price lists | Standard Selling (retail 249/449/799/299/349), DEMO Wholesale (×0.8), Standard Buying (×0.42) — **synthetic demo prices, not approved business prices** |
| Warehouses | DEMO Main Store, DEMO Online Fulfilment |
| Customers | Groups DEMO Retail/Wholesale/Hospitality; territories DEMO South/North/West India |
| Suppliers | DEMO Apiary Supplies, DEMO Glassworks, DEMO Packaging Works |
| Tax | Account "DEMO Output Tax", template "DEMO Tax 5 %" — **synthetic rate, not the confirmed GST rate** |
| Payments | Mode of payment "DEMO Online Gateway" |
| Quality | Template "DEMO Honey Batch Check" (synthetic checks, not lab results) |
| Stock settings | Batch numbers enabled, auto batch bundle on outward, FIFO; QIs allowed after receipt |

## Integration user (least privilege)
User `honeish-integration@example.com`, role **HONEISH Integration**:
- Read: masters, stock, batches, quality inspections, purchase orders, work orders, users/roles, stock ledger.
- Read/write/create: Customer, Contact, Address, Lead, Opportunity, Issue, Dynamic Link.
- Read/write/create/submit/cancel: Sales Order, Sales Invoice, Payment Entry, Delivery Note, Serial and Batch Bundle. Print: Sales Invoice (customer PDF).
API key/secret in `data/secrets/erpnext-demo-integration.json` (git-ignored).

## Modules used
Selling (SO, SI, credit notes), Accounts (Payment Entry, tax template), Stock (warehouses, batches, receipts, transfers, delivery notes), Buying (suppliers, PO), Quality (inspections), CRM (Lead, Issue). Manufacturing/HR/Projects are not configured for the demo.

## Moving to production (needs owner approval)
Create the real company only with owner-supplied legal details (legal name, GSTIN, PAN, address, tax registrations, bank); confirm GST rates/HSN codes; create real items/prices in ERPNext; point `HONEISH_ERP_*` at that site with a new integration key.
