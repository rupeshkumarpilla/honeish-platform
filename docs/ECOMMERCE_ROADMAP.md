# E-commerce roadmap

## Done (2026-12-03, demo environment)
- **Accounts**: register, email verification, sign-in/out, password reset, profile, addresses, wishlist, marketing consent, account deletion (anonymising).
- **Catalogue → shop**: purchasable price and stock state on product pages (approved prices only), add to cart, wishlist.
- **Cart**: guest (cookie) and signed-in carts, merge on sign-in, quantity/remove, coupon, delivery method, server-side totals and stock checks.
- **Checkout**: guest or saved address, India-only shipping, terms, idempotent order placement, "total changed" protection.
- **Payments**: simulated provider (success/fail/pending), signed webhooks applied exactly once, retry payment; Razorpay adapter inactive.
- **Orders**: state machine (pending payment → paid → processing → packed → shipped → delivered; cancelled; returned), timeline, customer tracking page, invoice PDF, customer cancel, return request; notifications (dev mailbox).
- **Admin**: orders & fulfilment, refunds, returns, customers, inventory, sales KPIs, coupons, message log, commerce settings, new capabilities and roles.
- **ERPNext**: isolated demo company and masters; Customer, Sales Order, Sales Invoice, Payment Entry, Delivery Note, credit notes, Leads/Opportunities, Issues; replay and conflicts.
- **Demo data**: 90-day synthetic history on both sides, reproducible and removable.

## Next (no business input needed)
1. Catalogue search, sort and compare on `/collection`.
2. Admin: return list view, bulk order actions, order notes.
3. Abandoned-cart cleanup job and automatic cancellation of orders unpaid after N hours.
4. Firefox/WebKit e2e and visual-regression snapshots.

## Needs your decision / data
| Item | Why |
|---|---|
| Legal company details (legal name, GSTIN, PAN, registered address, bank) | Needed for the real ERPNext company and tax invoices. Never invented. |
| GST rates, HSN codes, invoice format | The 5 % demo tax is synthetic. |
| Real prices, SKUs, stock | Demo prices are placeholders, not approved prices. |
| Payment gateway (e.g. Razorpay) sandbox → live | Activating any gateway needs your approval and keys. |
| Email (and optional WhatsApp/SMS) provider | Messages are only recorded today. |
| Shipping partner and rates | Flat demo rates today. |
| Returns/refund/cancellation policy text | Legal pages are drafts. |
| Go-live: production ERPNext, hosting, domain | Production changes need your approval. |
