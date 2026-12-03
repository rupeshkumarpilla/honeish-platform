# Admin analytics (`/admin` → Business overview)

APIs: `GET /v1/admin/analytics/overview?days|start&end&grain&demo` (one aggregated report, cached 60 s per range +
capability set), `GET /v1/admin/analytics/attention`, `GET /v1/admin/search?q=`. Code: `services/api/app/routers/admin_analytics.py`,
UI `apps/web/components/admin/{Insights,charts}.tsx` (dependency-free SVG; no chart library in any bundle).
ERPNext is never called from a dashboard request — only the connector's cache (`erp_record`) is read. Buckets use IST.

## Metric sources
| Metric | Source | Definition |
|---|---|---|
| Gross sales | Website orders | Σ grand total (incl. tax + shipping) of orders with payment paid/partially refunded/refunded, by placed date |
| Net sales | Website orders | Gross − refunded amounts. Revenue, **not profit** |
| Orders, AOV, growth | Website orders | Paid orders; AOV = net ÷ orders; growth vs previous equal-length period (null when no previous data) |
| By product / flavour / format, format-stacked trend | Order lines | Line totals of paid / partially refunded orders (fully refunded excluded) |
| Segment (retail/wholesale) | Orders `customer_kind` | Net sales and order counts |
| Order / payment status, payment failures | Orders, payments | Current status of orders placed in range; failed payment attempts in range |
| Refunds & cancellations trend | Refunds, orders | Refund count/amount by refund date; cancellations by placed date |
| Regions | Delivery address `state` | Net sales by Indian state (bar list; no map — only state-level data is reliable) |
| Customers: total, new, acquisition | Customer accounts | Registered accounts (guests excluded) |
| Buyers, new vs returning, repeat rate, CLV | Paid orders by email | Includes guests; returning = also bought before the range; CLV only with ≥ 20 buyers |
| Stock by warehouse / product, valuation | ERPNext Bin cache | actual − reserved; valuation = ERPNext `stock_value` |
| Days of cover, fast/slow movers | Bin + website sales | available ÷ average daily units sold in range |
| Stock ageing | ERPNext Batch cache | Units by batch age (manufacturing date or creation) |
| Stock movement | Website shipments | Units on shipped/delivered orders per period |
| Sales invoiced, credit notes, receivables, purchases, taxes & charges | ERPNext Sales Invoice / Purchase Order cache | Submitted documents in range; receivables = Σ outstanding; taxes & charges include shipping-charge rows |
| Payables, expenses, profit, cash flow | — | **Shown as unavailable** (Purchase Invoices, expenses, COGS, bank ledger not synced). Never estimated |

## Operational panel ("Needs attention", each links to the filtered list)
Paid > 24 h unprocessed · packed > 48 h unshipped · unpaid > 24 h · returns to decide · payment reconciliation (captured
payment on unpaid order, or paid order without a captured payment) · partial refunds needing a manual ERPNext credit note ·
failed / unprocessed sync jobs · low stock · unanswered wholesale quotes · unanswered enquiries · overdue lead follow-ups ·
unresolved tickets · system health (database, last ERPNext sync, stale flag, oldest pending job) · recent staff activity
(audit log, needs `audit.view`).

## Features
Date presets (7/30/90 days, 12 months, YTD, custom) and grouping (day/week/month/year, auto); previous-period comparison;
demo/real filter with a visible DEMO label; tooltips, legends, units, loading/empty/error states; accessible data table under
every chart; drill-down (status donut, segment bars, refunds chart, KPI cards → filtered order list); CSV export; print
stylesheet; customisable widgets (per browser); global search (orders, customers, enquiries, tickets, products —
capability-filtered); orders: URL filters, saved filters (per browser), bulk "start processing"/"mark packed".
Role-specific: sections are returned only for matching capabilities (finance needs `bi.finance`).

## Not built (next)
Server-side saved views shared between staff, configurable alert thresholds and notifications, Excel export, scheduled
reports, data import validation UI. Purchase Invoices/expenses sync would unlock payables, expenses and profit.
