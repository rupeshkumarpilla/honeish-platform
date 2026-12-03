# Integration architecture (website ⇄ ERPNext)

```
Website API (FastAPI, Postgres)                         ERPNext (never exposed publicly)
 ├─ state change + outbox row in ONE transaction          ▲
 ├─ /v1/connector/* (HMAC: key, timestamp, nonce)         │ REST, API key of "HONEISH Integration" user
 └──────────── leases events ◄── Connector worker ────────┘ (outbound only; pulls by `modified` cursor)
```

- **Outbox** (`outbox_event`): written in the same transaction as the business change. Leased with `FOR UPDATE SKIP LOCKED`; exponential backoff; dead-lettered after the retry limit or a non-retryable error (e.g. 403/417).
- **Connector** (`app/erp/connector.py`, `python -m app.erp.connector [--once]`): pushes leased events, then pulls changed ERPNext records by cursor. One failing event never stalls the batch.
- **Signed calls**: every connector request carries HMAC-SHA256 over method, path, timestamp, nonce and body; nonces are single-use (`idempotency_key` table) to stop replay.
- **Idempotency in ERPNext**: every handler first looks up the existing document by the web order number (`po_no` / `reference_no` / `return_against`) before creating, so retries and replays never duplicate.

## Push topics → ERPNext documents

| Topic | Created in ERPNext |
|---|---|
| `erp.customer.upsert` | Customer (found by email, else inserted) |
| `erp.order.submit` | Customer if needed + submitted **Sales Order** (taxes: demo 5 % output tax + shipping charge row; discount) |
| `erp.order.paid` | **Sales Invoice** (from SO) + **Payment Entry** (mode "DEMO Online Gateway") + invoice PDF uploaded back to the website |
| `erp.order.shipped` | **Delivery Note** (moves batch stock; posting date = ship date) |
| `erp.order.cancelled` | Unpaid: Sales Order cancelled. Invoiced: Sales Order **closed** (releases reservation) |
| `erp.order.refunded` | Full: **credit note** (return invoice) + refund Payment Entry. Partial: recorded as a sync conflict for a manual credit note |
| `erp.lead.upsert`, `erp.issue.upsert` | Lead / Issue |

Posting dates are calendar days in IST (`Asia/Kolkata`).

## Pull doctypes
Item, Item Price, Bin, Batch, Quality Inspection, Purchase Order, Work Order, Customer, Sales Order, Sales Invoice, User (roles), Lead — cached in `erp_record`, mapped where the website needs them.

## Operations
- **Monitoring**: Admin → ERPNext sync (cursors, outbox counts, dead letters, conflicts); Admin dashboard card; order list shows each order's `sync_status`.
- **Replay**: Admin → ERPNext sync → Retry (capability `sync.manage`) or `POST /v1/admin/sync/events/{id}/retry`.
- **Reconciliation**: order rows carry the ERPNext names (`erp_sales_order`, `erp_sales_invoice`, `erp_payment_entry`, `erp_delivery_note`, `erp_credit_note`); conflicts are listed in `sync_conflict`.
- **Configuration**: `HONEISH_ERP_URL`, `HONEISH_ERP_SITE`, `HONEISH_ERP_API_KEY/SECRET`, `HONEISH_ERP_COMPANY`, `HONEISH_ERP_COMPANY_ABBR` in `services/api/.env` (git-ignored). Dev points at the demo site (127.0.0.1:8081); the previous site settings are backed up in `data/secrets/api-env-frontend-site.bak`.
