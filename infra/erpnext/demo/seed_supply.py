# DEMO supply-side activity for HONEISH DEMO COMPANY (demo site only): purchase orders, purchase receipts (create
# batches + stock), stock transfers and quality inspections over the last ~95 days. Idempotent via DEMO remarks.
import json, random
import frappe
from frappe.utils import add_days, getdate, nowdate

assert frappe.local.site == "demo.honeish.localhost", "refusing to run outside the demo site"
COMPANY, ABBR = "HONEISH DEMO COMPANY", "HDEMO"
MAIN, ONLINE = f"DEMO Main Store - {ABBR}", f"DEMO Online Fulfilment - {ABBR}"
rnd = random.Random(42)
today = getdate(nowdate())
created = {"po": 0, "pr": 0, "qi": 0, "transfer": 0}

# integration role also needs to print invoices (PDF for customers)
from frappe.permissions import update_permission_property
update_permission_property("Sales Invoice", "HONEISH Integration", 0, "print", 1)
# synthetic post-receipt checks (demo only)
frappe.db.set_single_value("Stock Settings", "allow_to_make_quality_inspection_after_purchase_or_delivery", 1)
print("HONEISH_EXISTING", frappe.db.count("Purchase Order", {"supplier": ["like", "DEMO%"]}), frappe.db.count("Purchase Receipt"))

if frappe.db.exists("Purchase Receipt", {"remarks": ["like", "DEMO seed%"]}):
    print("HONEISH_SUPPLY_SKIP already seeded")
else:
    items = frappe.get_all("Item", filters={"item_code": ["like", "DEMO-%"]}, fields=["item_code", "item_group"])
    base = {"DEMO Glass Jars": 0, "DEMO Honey Sticks": 0, "DEMO Portion Packs": 0}
    def target(code):
        if code.endswith("JAR-250G"): return 260
        if code.endswith("JAR-500G"): return 220
        if code.endswith("JAR-1L"): return 110
        if code.endswith("STK-20"): return 180
        return 160
    LOW = {"DEMO-CAR-JAR-1L": 14, "DEMO-CIN-PCK-30": 18, "DEMO-LEM-JAR-1L": 16}   # deliberate low-stock scenarios
    suppliers = ["DEMO Apiary Supplies", "DEMO Glassworks", "DEMO Packaging Works"]
    for n, offset in enumerate((95, 62, 31)):
        day = add_days(today, -offset)
        lines = []
        for it in items:
            total = LOW.get(it.item_code, target(it.item_code))
            qty = max(1, round(total * (0.5, 0.3, 0.2)[n]))
            rate = frappe.db.get_value("Item Price", {"item_code": it.item_code, "price_list": "Standard Buying"}, "price_list_rate") or 100
            lines.append({"item_code": it.item_code, "qty": qty, "rate": rate, "schedule_date": day, "warehouse": MAIN})
        po = frappe.get_doc({"doctype": "Purchase Order", "supplier": suppliers[n], "company": COMPANY, "transaction_date": day,
                             "schedule_date": day, "set_warehouse": MAIN, "items": lines})
        po.insert(ignore_permissions=True); po.submit(); created["po"] += 1
        from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt
        pr = make_purchase_receipt(po.name)
        pr.posting_date, pr.set_posting_time = add_days(day, 3), 1
        pr.remarks = f"DEMO seed receipt {n + 1}"
        pr.insert(ignore_permissions=True); pr.submit(); created["pr"] += 1
        # incoming quality inspections on a few batches (synthetic checks, not lab results)
        for row in pr.items[:: max(1, len(pr.items) // 4)]:
            batch = frappe.db.get_value("Serial and Batch Entry", {"parent": row.serial_and_batch_bundle}, "batch_no") if row.get("serial_and_batch_bundle") else row.get("batch_no")
            qi = frappe.get_doc({"doctype": "Quality Inspection", "inspection_type": "Incoming", "reference_type": "Purchase Receipt",
                                 "reference_name": pr.name, "item_code": row.item_code, "batch_no": batch, "sample_size": 3,
                                 "report_date": add_days(day, 3), "inspected_by": "Administrator",
                                 "quality_inspection_template": "DEMO Honey Batch Check", "remarks": "DEMO synthetic inspection"})
            qi.insert(ignore_permissions=True)
            if qi.get("readings"):
                for r in qi.readings:
                    r.status = "Accepted"
            qi.status = "Rejected" if (n == 1 and created["qi"] == 5) else "Accepted"
            qi.save(ignore_permissions=True); qi.submit(); created["qi"] += 1
    # two internal transfers to the online fulfilment warehouse
    for d, code in ((50, "DEMO-ORG-JAR-500G"), (20, "DEMO-GIN-STK-20")):
        se = frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": "Material Transfer", "company": COMPANY,
                             "posting_date": add_days(today, -d), "set_posting_time": 1, "remarks": "DEMO seed transfer",
                             "items": [{"item_code": code, "qty": 10, "s_warehouse": MAIN, "t_warehouse": ONLINE}]})
        se.insert(ignore_permissions=True); se.submit(); created["transfer"] += 1
    frappe.db.commit()
    print("HONEISH_SUPPLY_OK", json.dumps(created))
