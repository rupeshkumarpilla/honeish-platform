"""Set up the real company "Honeish" (site `frontend`) for the website, with clearly labelled PLACEHOLDER values where the
owner has not supplied facts yet (owner request, 2026-12-04). Idempotent: existing records are left as they are.

Run (inside the ERPNext backend container, from sites/):
  docker cp data/owner-input/website-products.json frappe_docker-backend-1:/tmp/website-products.json
  docker exec -i frappe_docker-backend-1 bash -lc 'cd /home/frappe/frappe-bench/sites && ../env/bin/python -' \
      < infra/erpnext/setup_honeish_placeholders.py

Never invented here: GSTIN, PAN, bank account, opening stock or valuation (they would look real or post fake amounts).
PLACEHOLDERS (replace in ERPNext when known): company address + state, HSN 04090000 and GST 5 % on every item, shelf life
730 days, 1 L jar weight 1400 g. Item names, sizes and prices come from the website catalogue (concept products).
"""

import json

import frappe
from frappe.permissions import add_permission, update_permission_property

COMPANY, ABBR = "Honeish", "HNH"
NOTE = "PLACEHOLDER data (2026-12-04): HSN code, GST rate, shelf life and weight to be confirmed by the owner."
FORMAT = {  # website family -> (code, item group, display name, net weight in grams by pack)
    "SnapCard": ("SNP", "SnapCard", "SnapCard"),
    "Glass Jar": ("JAR", "Glass Jars", "Glass Jar"),
    "Honey Sticks": ("STK", "Honey Sticks", "Honey Sticks"),
    "Portion Packs": ("PCK", "Portion Packs", "Portion Packs"),
}
WEIGHT = {"250 g": 250, "500 g": 500, "1 L": 1400, "15 × 12 g snap-open portions": 180, "20 × 8 g sticks": 160,
          "30 × 8 g packs": 240}
PACK_CODE = {"250 g": "250G", "500 g": "500G", "1 L": "1L", "15 × 12 g snap-open portions": "15",
             "20 × 8 g sticks": "20", "30 × 8 g packs": "30"}

frappe.init(site="frontend", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")
assert frappe.db.get_value("Company", COMPANY, "abbr") == ABBR, "unexpected company"
log = []


def ensure(doctype, name, doc):
    if frappe.db.exists(doctype, name):
        log.append(f"exists   {doctype}: {name}")
        return frappe.get_doc(doctype, name)
    d = frappe.get_doc({"doctype": doctype, **doc})
    d.insert()
    log.append(f"created  {doctype}: {d.name}")
    return d


# ---------------------------------------------------------------- batches + expiry (owner decision)
ss = frappe.get_single("Stock Settings")
if not ss.get("enable_serial_and_batch_no_for_item"):
    ss.enable_serial_and_batch_no_for_item = 1
    ss.save()
    log.append("updated  Stock Settings: serial/batch numbers activated")

# ---------------------------------------------------------------- company address (PLACEHOLDER)
addr_title = "HONEISH Registered Office (PLACEHOLDER)"
if not frappe.db.exists("Address", {"address_title": addr_title}):
    a = frappe.get_doc({
        "doctype": "Address", "address_title": addr_title, "address_type": "Billing",
        "address_line1": "PLACEHOLDER - registered address line 1", "address_line2": "PLACEHOLDER - update in ERPNext",
        "city": "PLACEHOLDER City", "state": "Telangana", "pincode": "500001", "country": "India",
        "is_your_company_address": 1, "is_primary_address": 1, "is_shipping_address": 1,
        "gst_category": "Unregistered",
        "links": [{"link_doctype": "Company", "link_name": COMPANY}],
    })
    a.insert()
    log.append(f"created  Address: {a.name} (PLACEHOLDER, state Telangana is a placeholder)")
else:
    log.append("exists   Address: " + addr_title)

# ---------------------------------------------------------------- items + prices from the website catalogue
products = json.load(open("/tmp/website-products.json"))
mapping = {}
for p in products:
    code3, group, label = FORMAT[p["fam"]]
    item_code = f"HNH-{code3}-{p['flv'][:3].upper()}-{PACK_CODE[p['pack']]}"
    size = p["pack"].replace(" snap-open portions", "").replace(" sticks", "").replace(" packs", "")
    item_name = f"{p['flv']} Honey {label} {size}".strip()
    ensure("Item", item_code, {
        "item_code": item_code, "item_name": item_name[:140], "item_group": group, "stock_uom": "Nos",
        "is_stock_item": 1, "include_item_in_manufacturing": 0,
        "has_batch_no": 1, "create_new_batch": 1, "batch_number_series": f"{item_code}-.YY.-.####",
        "has_expiry_date": 1, "shelf_life_in_days": 730,
        "weight_per_unit": WEIGHT[p["pack"]], "weight_uom": "Gram",
        "gst_hsn_code": "04090000",
        "description": f"{item_name}. Website page: /collection/{p['slug']}. {NOTE}",
        "taxes": [{"item_tax_template": f"GST 5% - {ABBR}"}],
        "item_defaults": [{"company": COMPANY, "default_warehouse": f"Finished Goods - {ABBR}",
                           "default_price_list": "Standard Selling"}],
    })
    for price_list, amount in (("Standard Selling", p["retail"]), ("Wholesale", p["wholesale"])):
        if amount is None:
            continue  # no website price (e.g. SnapCard): no invented price
        if not frappe.db.exists("Item Price", {"item_code": item_code, "price_list": price_list}):
            frappe.get_doc({"doctype": "Item Price", "item_code": item_code, "price_list": price_list,
                            "price_list_rate": amount, "currency": "INR"}).insert()
            log.append(f"created  Item Price: {item_code} {price_list} {amount}")
    mapping[p["slug"]] = item_code

# ---------------------------------------------------------------- website integration role: what the shop needs
ROLE = "HONEISH Integration"
READ = ["read"]; RW = ["read", "write", "create"]; SUBMIT = ["read", "write", "create", "submit", "cancel"]


def perm(doctype, props):
    if not frappe.db.exists("DocType", doctype):
        return
    if not frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": ROLE}):
        add_permission(doctype, ROLE, 0)
    for prop in props:
        update_permission_property(doctype, ROLE, 0, prop, 1)


for d in ("Item", "Item Price", "Batch", "Bin", "Warehouse", "Price List", "Company", "Account", "Mode of Payment",
          "Territory", "Customer Group", "Quality Inspection", "Purchase Order", "Work Order", "Has Role", "User",
          "Sales Taxes and Charges Template", "Currency", "UOM", "Item Group", "Stock Ledger Entry"):
    perm(d, READ)
for d in ("Customer", "Contact", "Address", "Lead", "Opportunity", "Issue", "Dynamic Link"):
    perm(d, RW)
for d in ("Sales Order", "Sales Invoice", "Payment Entry", "Delivery Note", "Serial and Batch Bundle"):
    perm(d, SUBMIT)
perm("Sales Invoice", ["print"])
log.append("granted  HONEISH Integration: same commerce permissions as the demo site")

frappe.db.commit()
json.dump(mapping, open("/tmp/honeish-item-mapping.json", "w"), indent=1)
print("\n".join(log))
print(f"items: {frappe.db.count('Item', {'item_code': ['like', 'HNH-%']})}, "
      f"prices: {frappe.db.count('Item Price', {'item_code': ['like', 'HNH-%']})}")
frappe.destroy()
