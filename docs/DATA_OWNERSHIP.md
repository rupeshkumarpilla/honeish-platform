# Data ownership

One system owns each fact; the other holds a copy. Conflicts resolve towards the owner.

| Data | Owner | Copy / direction | Notes |
|---|---|---|---|
| Item master, item codes, UOM, item groups | ERPNext | Website (pull, `Item`) | Website keeps presentation only (copy, renders, SEO). |
| Selling prices (price lists) | ERPNext | Website (pull, `Item Price`) | A pulled price is **not public until approved** in Admin. A changed price withdraws approval. |
| Stock (Bin actual/reserved) | ERPNext | Website (pull, `Bin`) | Sellable = actual − reserved − web orders not yet reserved in ERPNext. |
| Batches, quality inspections | ERPNext | Website (pull) | Public batch pages show only what Admin publishes. |
| Purchasing, suppliers, receipts, transfers | ERPNext | — | Never edited from the website. |
| Customer accounts, passwords, sessions, addresses, wishlist, preferences | Website | ERPNext `Customer` (push, name/email/phone/group) | Passwords and sessions never leave the website. |
| Cart, checkout, coupons | Website | Coupon discount pushed on the order | — |
| Web order (number, lines, totals, status, timeline) | Website | ERPNext `Sales Order` (push, `po_no` = order number) | Website status is the customer-facing truth. |
| Payment capture, refunds (gateway side) | Payment provider → website | ERPNext `Payment Entry` (push) | Provider events applied exactly once (unique provider + event id). |
| Tax invoice, credit note (accounting documents) | ERPNext | Website stores the invoice PDF (pull after creation) | Website never computes accounting documents itself. |
| Delivery note, stock movement | ERPNext | Created from the website "shipped" event | — |
| Leads, opportunities, support issues | Website captures → ERPNext CRM | Push | ERPNext is the CRM of record after creation. |
| Staff identities and roles | ERPNext | Website (pull, `User`/roles) | Website maps roles to capabilities (`role_capability`). |
| Website content, media, SEO, banners, campaigns | Website | — | — |
| Legal/statutory company details | Owner (not yet provided) | — | Never invented. Demo uses "HONEISH DEMO COMPANY". |

Demo separation: demo records live on the separate ERPNext site `demo.honeish.localhost` and are flagged `is_demo`/`DEMO`/`@example.com` in the website database. See `DEMO_DATA_CATALOGUE.md`.
