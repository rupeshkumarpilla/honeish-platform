# Demo data catalogue

All demo data is synthetic and identifiable: `DEMO` in names, `is_demo = true`, `@example.com` emails (mail is recorded as
*suppressed*, never sent), phone numbers starting `+91 0…` (not diallable), addresses on "DEMO … Test Lane". No real
customer, supplier, price, tax rate or legal detail is used.

## Where it lives
| Side | Location |
|---|---|
| ERPNext | Separate site `demo.honeish.localhost` (127.0.0.1:8081), company **HONEISH DEMO COMPANY** (HDEMO). The real site `frontend` is untouched. |
| Website | Development database `honeish` (flags above). The automated tests use `honeish_test` and truncate it. |

## How it was created (reproducible)
```bash
infra/erpnext/demo/run.sh setup_demo_company.py      # company, masters, integration user
infra/erpnext/demo/run.sh seed_supply.py             # supply history (ERPNext)
cd services/api
uv run python -m app.cli demo-map                    # map 25 website products to DEMO item codes
uv run python -m app.erp.connector --once            # pull items, prices, stock
uv run python -m app.cli demo-approve-prices         # approve the synthetic prices (demo only)
uv run python -m app.cli demo-generate --days 90     # website history (seeded, repeatable)
uv run python -m app.erp.connector --once            # push it into ERPNext
```

## Contents (generated 2026-12-03, seed 7)
| Area | Records | Scenarios |
|---|---|---|
| Supply (ERPNext) | 3 purchase orders + 3 receipts (days −95/−62/−31), 75 batches, 15 quality inspections (1 rejected), 2 stock transfers | Replenishment cycles; three deliberately scarce items (Cardamom 1 L, Lemon 1 L, Cinnamon portion packs) |
| Customers | 56 accounts (48 retail, 8 trade "DEMO … Co"), verified, default address; + guest checkouts | Repeat buyers (12 loyal), marketing consent mix |
| Orders | 214 over 90 days (weekend and festive-campaign peaks) | 168 delivered · 3 shipped / recent in progress · 20 failed-then-retried payments · 10 abandoned (some with failed payment) · 1 bank-pending · 13 cancelled before payment · 14 cancelled after payment (full refund + credit note) · 8 returns (refund) · 4 partial goodwill refunds · 36 with coupons |
| ERPNext documents (counted 2026-12-03, incl. smoke/e2e test orders) | 230 Sales Orders (23 cancelled, 15 closed), 217 Sales Invoices + 217 receipt Payment Entries (217 invoice PDFs stored on the website), 176 Delivery Notes, 15 credit notes + 15 refund Payment Entries, 153 Customers, 15 Leads + 15 Opportunities, 10 Issues | Partial refunds appear as sync conflicts for a manual credit note (by design) |
| Coupons | DEMO-WELCOME10 (10 %, once per customer), DEMO-FREESHIP (over ₹499), DEMO-TRADE5 (trade only), DEMO-FESTIVE15 (expired) | Valid, limited, wrong customer type, expired |
| CRM | 14 enquiries → leads (+ opportunities in ERPNext) across pipeline stages | B2B quote, distributor, hotel, corporate gifting |
| Support | 10 tickets → ERPNext Issues | Order status, quality complaint, batch lookup, trade price list |
| Marketing | 3 campaigns (2 ended, 1 active) with UTM tags | — |
| Messages | Verification, order confirmation, payment failed, shipped, delivered, cancelled, refund | All *suppressed* (demo recipients) |

## Known exception scenario (kept on purpose)
Two shipment syncs are dead-lettered: ERPNext refused Delivery Notes for scarce 1 L jars because the backdated ship date
precedes the batch receipt that covers them (ERPNext stock is date-aware). They show the dead-letter → Admin → ERPNext sync →
replay path. The generator now avoids scarce items before their replenishment, so a fresh run does not repeat this.

## Reset / removal
```bash
cd services/api && uv run python -m app.cli demo-reset     # website demo records (orders, customers, coupons, CRM, tickets, campaigns, messages)
uv run python -m app.cli demo-unmap                         # unlink products from DEMO items and drop synced prices
```
ERPNext demo documents stay on the demo site; remove them by dropping the demo site (needs your approval — it is a destructive operation). The audit trail keeps its entries (append-only hash chain).
