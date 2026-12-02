# Idempotent ERPNext setup for HONEISH. Run inside the bench (see infra/erpnext/setup.sh).
# Creates: HONEISH roles (assigned to staff in ERPNext), a least-privilege "HONEISH Integration" role,
# and an API-only integration user. Prints the API key/secret ONLY into the file given by HONEISH_KEY_FILE.
import json, os
import frappe

HONEISH_ROLES = ["HONEISH Administrator", "HONEISH Content Editor", "HONEISH Content Publisher", "HONEISH Sales",
                 "HONEISH Support", "HONEISH Quality", "HONEISH Marketing", "HONEISH HR", "HONEISH Catalogue",
                 "HONEISH Analyst"]
READ = ["Item", "Item Price", "Batch", "Quality Inspection", "Bin", "Sales Invoice", "Sales Order", "Purchase Order",
        "Work Order", "Customer", "Price List", "Country", "Has Role"]
WRITE = ["Lead", "Opportunity", "Issue"]
USER = "honeish-integration@example.com"

for r in HONEISH_ROLES + ["HONEISH Integration"]:
    if not frappe.db.exists("Role", r):
        frappe.get_doc({"doctype": "Role", "role_name": r, "desk_access": 1 if r != "HONEISH Integration" else 0}).insert(ignore_permissions=True)

def perm(doctype, write):
    if frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": "HONEISH Integration"}):
        return
    if not frappe.db.exists("DocType", doctype):
        return
    from frappe.permissions import add_permission, update_permission_property
    add_permission(doctype, "HONEISH Integration", 0)
    for prop in (["read", "write", "create"] if write else ["read"]):
        update_permission_property(doctype, "HONEISH Integration", 0, prop, 1)

for d in READ: perm(d, False)
for d in WRITE: perm(d, True)
perm("User", False)  # read users + their roles (role sync); no write

if not frappe.db.exists("User", USER):
    u = frappe.get_doc({"doctype": "User", "email": USER, "first_name": "HONEISH Integration",
                        "user_type": "System User", "send_welcome_email": 0, "enabled": 1})
    u.insert(ignore_permissions=True)
u = frappe.get_doc("User", USER)
if "HONEISH Integration" not in [r.role for r in u.roles]:
    u.add_roles("HONEISH Integration")
key_file = os.environ.get("HONEISH_KEY_FILE")
if key_file and not u.api_key:
    from frappe.core.doctype.user.user import generate_keys
    secret = generate_keys(USER)["api_secret"]
    frappe.db.commit()
    with open(key_file, "w") as fh:
        json.dump({"api_key": frappe.db.get_value("User", USER, "api_key"), "api_secret": secret}, fh)
frappe.db.commit()
print("HONEISH_SETUP_OK", frappe.db.get_value("User", USER, "name"), len(HONEISH_ROLES))
