# HONEISH DEMO COMPANY — synthetic business setup for the isolated ERPNext site demo.honeish.localhost.
# Idempotent. Every record is prefixed "DEMO" (or lives under the DEMO company) so it can be found and removed.
# Nothing here is real legal, tax or financial information: prices, costs and the tax rate are synthetic.
# Run inside the bench:   infra/erpnext/demo/run.sh setup_demo_company.py
import json, os
import frappe
from frappe.utils import getdate

assert frappe.local.site == "demo.honeish.localhost", "refusing to run outside the demo site"
COMPANY, ABBR = "HONEISH DEMO COMPANY", "HDEMO"
log = []

# ---------------------------------------------------------------- setup wizard (company, fiscal year, chart of accounts)
if not frappe.db.get_single_value("System Settings", "setup_complete"):
    from frappe.desk.page.setup_wizard.setup_wizard import setup_complete
    setup_complete({
        "language": "English", "country": "India", "timezone": "Asia/Kolkata", "currency": "INR",
        "full_name": "DEMO Administrator", "email": "demo-admin@example.com",
        "company_name": COMPANY, "company_abbr": ABBR, "chart_of_accounts": "Standard",
        "fy_start_date": "2026-04-01", "fy_end_date": "2027-03-31", "setup_demo": 0,
    })
    frappe.db.commit()
    log.append("setup wizard complete")

def ensure(doctype, name, **fields):
    if frappe.db.exists(doctype, name):
        return frappe.get_doc(doctype, name)
    doc = frappe.get_doc({"doctype": doctype, **fields})
    doc.insert(ignore_permissions=True)
    return doc

# ---------------------------------------------------------------- stock settings for batch-tracked honey
ss = frappe.get_single("Stock Settings")
for f, v in (("enable_serial_and_batch_no_for_item", 1), ("auto_create_serial_and_batch_bundle_for_outward", 1), ("pick_serial_and_batch_based_on", "FIFO"),
             ("use_naming_series", 1), ("naming_series_prefix", "DEMO-B-")):
    if ss.meta.has_field(f):
        ss.set(f, v)
ss.save(ignore_permissions=True)

# ---------------------------------------------------------------- item groups, warehouses
ensure("Item Group", "DEMO Honey", item_group_name="DEMO Honey", parent_item_group="All Item Groups", is_group=1)
for g in ("DEMO Glass Jars", "DEMO Honey Sticks", "DEMO Portion Packs"):
    ensure("Item Group", g, item_group_name=g, parent_item_group="DEMO Honey")
parent_wh = frappe.db.get_value("Warehouse", {"company": COMPANY, "is_group": 1}, "name")
for w in ("DEMO Main Store", "DEMO Online Fulfilment"):
    if not frappe.db.exists("Warehouse", f"{w} - {ABBR}"):
        ensure("Warehouse", f"{w} - {ABBR}", warehouse_name=w, company=COMPANY, parent_warehouse=parent_wh)

# ---------------------------------------------------------------- items: 5 proposed flavours x 25 configurations
FLAVOURS = [("ORG", "Original"), ("GIN", "Ginger"), ("LEM", "Lemon"), ("CIN", "Cinnamon"), ("CAR", "Cardamom")]
CONFIGS = [("JAR-250G", "Glass Jar 250 g", "DEMO Glass Jars", 249, "original-honey-glass-jars-250-g"),
           ("JAR-500G", "Glass Jar 500 g", "DEMO Glass Jars", 449, "glass-jars-500-g"),
           ("JAR-1L", "Glass Jar 1 L", "DEMO Glass Jars", 799, "glass-jars-1-l"),
           ("STK-20", "Honey Sticks 20 x 8 g", "DEMO Honey Sticks", 299, "honey-sticks"),
           ("PCK-30", "Portion Packs 30 x 8 g", "DEMO Portion Packs", 349, "portion-packs")]
items = []
for fcode, fname in FLAVOURS:
    for ccode, cname, group, price, _ in CONFIGS:
        code = f"DEMO-{fcode}-{ccode}"
        items.append((code, price))
        if not frappe.db.exists("Item", code):
            ensure("Item", code, item_code=code, item_name=f"DEMO {fname} Honey {cname}", item_group=group, stock_uom="Nos",
                   is_stock_item=1, has_batch_no=1, create_new_batch=1, batch_number_series=f"DEMO-{fcode}-.#####",
                   include_item_in_manufacturing=0, description=f"Synthetic demo item. {fname} is a proposed flavour; no recipe or claims.",
                   item_defaults=[{"company": COMPANY, "default_warehouse": f"DEMO Main Store - {ABBR}"}])

# ---------------------------------------------------------------- price lists (synthetic prices, INR)
ensure("Price List", "DEMO Wholesale", price_list_name="DEMO Wholesale", currency="INR", selling=1)
for code, price in items:
    for pl, rate in (("Standard Selling", price), ("DEMO Wholesale", round(price * 0.8)), ("Standard Buying", round(price * 0.42))):
        if not frappe.db.exists("Item Price", {"item_code": code, "price_list": pl}):
            frappe.get_doc({"doctype": "Item Price", "item_code": code, "price_list": pl, "price_list_rate": rate}).insert(ignore_permissions=True)

# ---------------------------------------------------------------- groups, territories, sales people, suppliers
for g in ("DEMO Retail", "DEMO Wholesale", "DEMO Hospitality"):
    ensure("Customer Group", g, customer_group_name=g, parent_customer_group="All Customer Groups")
for t in ("DEMO South India", "DEMO North India", "DEMO West India"):
    ensure("Territory", t, territory_name=t, parent_territory="All Territories")
ensure("Supplier Group", "DEMO Suppliers", supplier_group_name="DEMO Suppliers", parent_supplier_group="All Supplier Groups")
for s in ("DEMO Apiary Supplies", "DEMO Glassworks", "DEMO Packaging Works"):
    ensure("Supplier", s, supplier_name=s, supplier_group="DEMO Suppliers", country="India")
ensure("Sales Person", "DEMO Sales Executive", sales_person_name="DEMO Sales Executive", parent_sales_person="Sales Team")

# ---------------------------------------------------------------- synthetic tax: clearly NOT a statement of the real GST rate
duties = frappe.db.get_value("Account", {"company": COMPANY, "account_name": "Duties and Taxes", "is_group": 1}, "name")
tax_acc = f"DEMO Output Tax - {ABBR}"
if not frappe.db.exists("Account", tax_acc):
    ensure("Account", tax_acc, account_name="DEMO Output Tax", parent_account=duties, company=COMPANY, account_type="Tax")
tmpl = f"DEMO Tax 5% - {ABBR}"
if not frappe.db.exists("Sales Taxes and Charges Template", tmpl):
    frappe.get_doc({"doctype": "Sales Taxes and Charges Template", "title": "DEMO Tax 5%", "company": COMPANY,
                    "taxes": [{"charge_type": "On Net Total", "account_head": tax_acc, "rate": 5, "description": "DEMO tax (synthetic rate)"}]}
                   ).insert(ignore_permissions=True)

# ---------------------------------------------------------------- payment mode, quality template
bank = frappe.db.get_value("Account", {"company": COMPANY, "account_type": "Bank", "is_group": 0}, "name") or \
       frappe.db.get_value("Account", {"company": COMPANY, "account_type": "Cash", "is_group": 0}, "name")
if not frappe.db.exists("Mode of Payment", "DEMO Online Gateway"):
    frappe.get_doc({"doctype": "Mode of Payment", "mode_of_payment": "DEMO Online Gateway", "type": "Bank",
                    "accounts": [{"company": COMPANY, "default_account": bank}]}).insert(ignore_permissions=True)
for p in ("DEMO Appearance check", "DEMO Seal and label check"):
    ensure("Quality Inspection Parameter", p, parameter=p)
if not frappe.db.exists("Quality Inspection Template", "DEMO Honey Batch Check"):
    frappe.get_doc({"doctype": "Quality Inspection Template", "quality_inspection_template_name": "DEMO Honey Batch Check",
                    "item_quality_inspection_parameter": [{"specification": "DEMO Appearance check", "value": "OK", "numeric": 0},
                                                          {"specification": "DEMO Seal and label check", "value": "OK", "numeric": 0}]}
                   ).insert(ignore_permissions=True)

# ---------------------------------------------------------------- integration role + API user (scoped to what the shop needs)
ROLE = "HONEISH Integration"
ensure("Role", ROLE, role_name=ROLE, desk_access=0)
from frappe.permissions import add_permission, update_permission_property
def perm(doctype, props):
    if not frappe.db.exists("DocType", doctype):
        return
    if not frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": ROLE}):
        add_permission(doctype, ROLE, 0)
    for prop in props:
        update_permission_property(doctype, ROLE, 0, prop, 1)
READ = ["read"]; RW = ["read", "write", "create"]; SUBMIT = ["read", "write", "create", "submit", "cancel"]
for d in ("Item", "Item Price", "Batch", "Bin", "Warehouse", "Price List", "Company", "Account", "Mode of Payment", "Territory",
          "Customer Group", "Quality Inspection", "Purchase Order", "Work Order", "Has Role", "User",
          "Sales Taxes and Charges Template", "Currency", "UOM", "Item Group", "Stock Ledger Entry"):
    perm(d, READ)
for d in ("Customer", "Contact", "Address", "Lead", "Opportunity", "Issue", "Dynamic Link"):
    perm(d, RW)
for d in ("Sales Order", "Sales Invoice", "Payment Entry", "Delivery Note", "Serial and Batch Bundle"):
    perm(d, SUBMIT)  # the bundle is created and submitted with each Delivery Note / credit note (batch-tracked stock)
perm("Sales Invoice", ["print"])  # invoice PDF for the customer's account page
USER = "honeish-integration@example.com"
if not frappe.db.exists("User", USER):
    frappe.get_doc({"doctype": "User", "email": USER, "first_name": "HONEISH Integration (DEMO)", "user_type": "System User",
                    "send_welcome_email": 0, "enabled": 1}).insert(ignore_permissions=True)
u = frappe.get_doc("User", USER)
if ROLE not in [r.role for r in u.roles]:
    u.add_roles(ROLE)
key_file = os.environ.get("HONEISH_KEY_FILE")
if key_file and not u.api_key:
    from frappe.core.doctype.user.user import generate_keys
    secret = generate_keys(USER)["api_secret"]
    frappe.db.commit()
    with open(key_file, "w") as fh:
        json.dump({"api_key": frappe.db.get_value("User", USER, "api_key"), "api_secret": secret}, fh)
frappe.db.commit()
print("HONEISH_DEMO_OK", json.dumps({"company": frappe.db.exists("Company", COMPANY), "items": frappe.db.count("Item", {"item_code": ["like", "DEMO-%"]}),
      "log": log}))
