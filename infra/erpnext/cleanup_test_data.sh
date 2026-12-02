#!/usr/bin/env bash
# Deletes ONLY records created by the live integration tests (marked honeish-test / HONEISH-TEST) from local ERPNext.
set -euo pipefail
C="${ERP_CONTAINER:-frappe_docker-backend-1}"; SITE="${ERP_SITE:-frontend}"
PY='import frappe
n=0
for d,f in [("Opportunity",{"party_name":["in",frappe.get_all("Lead",{"email_id":["like","honeish-test%"]},pluck="name")]}),("Lead",{"email_id":["like","honeish-test%"]}),("Issue",{"raised_by":["like","honeish-test%"]})]:
    for name in frappe.get_all(d,filters=f,pluck="name"):
        frappe.delete_doc(d,name,force=1,ignore_permissions=True); n+=1
frappe.db.commit(); print("HONEISH_CLEANUP", n)'
printf '%s\n' "exec('''$PY''')" | docker exec -i "$C" bash -lc "cd /home/frappe/frappe-bench && bench --site $SITE console" 2>/dev/null | grep -o "HONEISH_CLEANUP [0-9]*" || true
