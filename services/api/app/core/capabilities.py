"""HONEISH capabilities and the default ERPNext role mapping.

Roles are assigned to people in ERPNext only. This module maps ERPNext role names to what the HONEISH admin
allows; the mapping itself is stored in `role_capability` and editable by holders of `settings.manage`.
"""

CAPABILITIES: dict[str, str] = {
    "dashboard.view": "See the dashboard",
    "products.edit": "Edit website product presentation, 3D and SEO",
    "prices.approve": "Approve prices for public display",
    "quality.manage": "Manage batches, lab reports and their public visibility",
    "quality.verify": "Verify lab reports (privileged)",
    "content.edit": "Write and edit content drafts",
    "content.publish": "Approve, schedule, publish and unpublish content",
    "assets.manage": "Upload and organise digital assets",
    "assets.approve": "Approve assets for public use",
    "crm.view": "View leads and enquiries",
    "crm.manage": "Work leads, pipelines and enquiries",
    "support.manage": "Handle support tickets",
    "careers.manage": "Manage openings and applications (personal data)",
    "marketing.manage": "Campaigns, segments, banners and subscribers",
    "seo.manage": "SEO/GEO settings and redirects",
    "analytics.view": "Website and marketing analytics",
    "bi.operations": "Inventory, procurement, manufacturing and quality BI",
    "bi.finance": "Sales, finance and GST BI (privileged)",
    "settings.manage": "Regions, locales, feature flags and role mapping (privileged)",
    "audit.view": "Audit trail and security events",
    "security.manage": "Resolve security events, revoke sessions (privileged)",
    "sync.manage": "Inspect and retry ERPNext synchronisation",
    "orders.view": "View orders, timelines, invoices and sales reports",
    "orders.manage": "Process, pack, ship, deliver and cancel orders; handle returns",
    "orders.refund": "Issue refunds (privileged)",
    "customers.view": "View customer accounts and the message log (personal data)",
    "customers.manage": "Disable customer accounts and change their type",
    "inventory.view": "Stock levels and low-stock alerts",
    "coupons.manage": "Create and manage coupons",
}
ALL = sorted(CAPABILITIES)
# Privileged capabilities need a recent re-authentication ("elevated" session) before use.
PRIVILEGED = {
    "orders.refund",
    "prices.approve",
    "quality.verify",
    "bi.finance",
    "settings.manage",
    "security.manage",
}

HONEISH_ROLES: dict[str, list[str]] = {
    "System Manager": ALL,
    "HONEISH Administrator": ALL,
    "HONEISH Content Editor": ["dashboard.view", "content.edit", "assets.manage", "seo.manage"],
    "HONEISH Content Publisher": [
        "dashboard.view",
        "content.edit",
        "content.publish",
        "assets.manage",
        "assets.approve",
        "seo.manage",
    ],
    "HONEISH Sales": [
        "dashboard.view",
        "crm.view",
        "crm.manage",
        "analytics.view",
        "orders.view",
        "customers.view",
    ],
    "HONEISH Support": ["dashboard.view", "support.manage", "crm.view", "orders.view", "customers.view"],
    "HONEISH Fulfilment": ["dashboard.view", "orders.view", "orders.manage", "inventory.view"],
    "HONEISH Quality": ["dashboard.view", "quality.manage", "quality.verify", "bi.operations"],
    "HONEISH Marketing": [
        "dashboard.view",
        "marketing.manage",
        "analytics.view",
        "seo.manage",
        "content.edit",
        "coupons.manage",
    ],
    "HONEISH HR": ["dashboard.view", "careers.manage"],
    "HONEISH Catalogue": ["dashboard.view", "products.edit", "prices.approve", "assets.manage"],
    "HONEISH Analyst": ["dashboard.view", "analytics.view", "bi.operations", "inventory.view", "orders.view"],
    "Accounts Manager": ["dashboard.view", "bi.finance", "bi.operations", "orders.view", "orders.refund"],
}
