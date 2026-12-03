# Security review — commerce (2026-12-03)

Self-review of the code added for the shop, admin commerce and ERPNext sync. Not an external audit.

| Area | Control | Verified by |
|---|---|---|
| Customer auth | Argon2 password hashes; 10+ char passwords; email verification before sign-in; lockout after 8 failures (15 min); login/register/forgot/checkout rate limits; registration and reset answers never reveal whether an email exists | pytest `test_register_*`, `test_duplicate_registration_*`, `test_password_reset` |
| Sessions | Random tokens stored hashed; HttpOnly, SameSite=Lax, Secure in production; logout and account deletion revoke them | pytest |
| CSRF | Shop API is JSON-only and requires the custom `X-Honeish-Shop` header (not sendable cross-site without CORS); admin uses a per-session CSRF token | pytest `test_shop_writes_require_custom_header`, admin tests |
| Authorisation | Customers only see their own orders; guests need the per-order access token (stored hashed, compared in constant time; kept in sessionStorage, not in URLs after checkout); admin endpoints capability-checked; refunds and commerce settings privileged (re-auth) | pytest `test_customer_cannot_see_others_orders`, `test_refunds_need_permission_*` |
| Payments | Simulated provider only (no real money); provider events HMAC-verified and applied exactly once (unique provider+event id); capture after cancellation refunds automatically; Razorpay adapter present but inactive | pytest `test_webhook_exactly_once_and_signature`, `test_capture_after_cancel_is_refunded` |
| Integrity | Checkout requires an Idempotency-Key and the total the customer saw; cart row lock; order row locks + version check for staff actions; refunds idempotent and capped | pytest `test_checkout_is_idempotent_*`, `test_admin_fulfilment_*` |
| Stock/price tampering | Prices and stock are computed server-side from approved prices and ERPNext stock; client totals are only compared, never trusted | pytest `test_stock_limits_*`, `test_coupons` |
| ERPNext | Not exposed (127.0.0.1 only); connector is outbound-only with a least-privilege API user; signed connector calls with single-use nonces; keys only in git-ignored files | live sync runs, `docs/ERPNext_IMPLEMENTATION.md` |
| Privacy | Account deletion anonymises the account and its orders (keeps amounts + place of supply for tax); staff viewing a customer is audited; CSV export neutralises formula injection; dev mailbox masks tokens; demo emails suppressed | pytest `test_account_deletion_anonymises_orders` |
| Headers | Existing strict CSP (no third-party origins), frame-ancestors none, no inline third-party scripts | existing e2e |

**Open items before production**
1. Choose and approve a real payment gateway (sandbox first) and an email provider; configure webhook secrets.
2. Confirm GST registration, rates and invoice format with the business/accountant; replace the synthetic 5 % rate.
3. External penetration test and dependency audit on the final build; enable MFA for all staff.
4. Decide data-retention periods (orders/invoices, abandoned carts, messages) and publish them in the privacy policy.
