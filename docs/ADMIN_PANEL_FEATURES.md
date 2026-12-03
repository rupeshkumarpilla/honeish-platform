# Admin panel features (`/admin`)

Sign-in with staff accounts (MFA optional, lockout, session cookie + CSRF). Roles are assigned **in ERPNext**; the admin maps
roles to capabilities (Settings → Role mapping). Privileged capabilities need a password re-confirmation within 15 minutes.

| Section | What it does | Capability |
|---|---|---|
| Dashboard | KPI cards, ERPNext sync health, security alerts | `dashboard.view` |
| **Orders** | Filter by status/customer type/demo, search, CSV export (formula-injection safe); drawer with lines, totals, address, payments, refunds, shipments, returns, ERPNext document names, invoice PDF, timeline; actions: start processing, pack, ship (carrier + tracking), deliver, cancel (auto-refund if paid); packing slip (printable) | `orders.view`, `orders.manage` |
| Refunds | Full or partial, idempotent (Idempotency-Key), capped at the remaining amount | `orders.refund` (privileged) |
| Returns | Approve / reject; "goods received" restocks quantities and refunds the returned share | `orders.manage` (+ `orders.refund`) |
| **Customers** | Search, type/demo filters, lifetime orders and spend; detail with addresses and orders (viewing is audited); disable/enable, retail ↔ trade | `customers.view`, `customers.manage` |
| **Inventory** | Sellable stock per product from ERPNext (actual − reserved − open web orders), low/out-of-stock alerts | `inventory.view` |
| **Sales** | Revenue (net of refunds), paid orders, AOV, customers/repeat, refunds, unpaid/failed, sync backlog; daily revenue chart; by flavour, format, top products, retail vs trade; vs previous period; 7–365 days; demo filter | `orders.view` |
| **Coupons** | Percent / fixed / free shipping; minimum, total and per-customer limits; customer type; validity window | `coupons.manage` |
| **Customer messages** | Dev mailbox of every customer email (tokens masked); provider status | `customers.view` |
| Settings → Commerce | Tax rate/label (synthetic until confirmed), shipping methods and free-shipping thresholds, low-stock threshold, per-line limit | `settings.manage` (privileged) |
| CRM, Support, Products & prices, Batches & lab reports, Assets, Content, SEO, Marketing, Analytics, Careers | Existing modules (unchanged) | various |
| ERPNext sync | Cursors, outbox, dead letters with **Retry**, conflicts | `sync.manage` |
| Security & audit | Hash-chained audit log, security events, sessions | `audit.view`, `security.manage` |

Default role mapping additions: **HONEISH Fulfilment** (orders view/manage, inventory); Support and Sales see orders and customers;
Marketing manages coupons; Analyst sees inventory and sales; Accounts Manager can refund.
