# Architecture

```
Browser ──HTTPS──> Next.js (apps/web) ──/api/v1, /media (same origin)──> FastAPI (services/api) ──> PostgreSQL
                                                                              ▲         │ outbox / job tables
ERPNext <──REST (token)── Connector (runs beside ERPNext, outbound only) ──HMAC─┘         └─ Worker (schedules, retention)
```

- **One origin.** The website proxies the API, so the staff session cookie is `HttpOnly; SameSite=Strict` and CSRF-bound.
- **No Redis/queue broker.** Jobs use PostgreSQL (`outbox_event` with `FOR UPDATE SKIP LOCKED`, retries with backoff, dead-letter).
- **Storage abstraction.** `local` (default, outside the source tree) or `s3` (any S3-compatible store). Private files are only streamed by the API with permission checks; public files require approval.
- **3D.** Blender → GLB (meshopt) with hero and lite LODs; three.js/R3F scenes load lazily; quality tiers (high/balanced/light) from device, GPU, memory and network; never removed on mobile; static renders as fallback; every message also in HTML.

## Data ownership

| Owner | Records |
| --- | --- |
| ERPNext | Items/variants, prices (Item Price), batches, quality inspections, stock (Bin), customers, orders, invoices, procurement, manufacturing, GST/accounting, **user roles** |
| HONEISH API | Website presentation (copy, SEO, 3D, images), content/CMS with revisions, enquiries, CRM pipeline stages and activities, support tickets, careers, DAM, marketing, analytics, audit |

ERPNext data is cached read-only (`erp_record`, `price`, `batch`, `quality_inspection`). Prices synced from ERPNext are hidden until approved in the admin; any ERPNext change revokes approval. Batch `public` flags and lab-report verification are website decisions.

## Access control

Authentication: HONEISH (Argon2id, optional TOTP, lockout, rate limits, 15-minute re-authentication for privileged actions).
Authorisation: roles are assigned **in ERPNext** (`HONEISH *` roles, `System Manager`), synced by the connector, and mapped to capabilities in `role_capability`. A break-glass administrator exists for bootstrap/outage. Every write is in a hash-chained audit log (`/admin/security`).

## Safety switches (cannot be enabled from the admin)

Cart, checkout, payments, customer registration, orders, promotions, loyalty enrolment/transactions and notification channels are locked off until the business decides. Notification delivery is a pluggable, undecided choice: support replies are recorded and shown on the visitor's tracking page only.

## Production hosting recommendation

- **Website stack** (web, api, worker, PostgreSQL via CloudNativePG): any conformant Kubernetes (`infra/k8s`), or a single VM with `infra/compose/stack.yaml` while traffic is small.
- **ERPNext**: keep it **off** the public cluster. Best: a managed Frappe host or a dedicated private VM (frappe_docker) with automated backups; reachable only over a private network/VPN for staff. Never expose its database or Redis.
- **While ERPNext stays on the MacBook**: run the connector on the Mac. It only makes outbound HTTPS calls to the public site (`/api/v1/connector/*`, HMAC + nonce + 5-minute window), so no inbound port or tunnel to the Mac is needed. If the Mac is offline, enquiries queue in the outbox and sync later.
