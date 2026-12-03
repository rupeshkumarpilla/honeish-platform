"""ERPNext connector: runs next to ERPNext and makes OUTBOUND calls only (to ERPNext and to the HONEISH API).

    uv run python -m app.erp.connector --once        # one pull + push cycle
    uv run python -m app.erp.connector               # loop (default every 60 s)

Pull: for each doctype, fetch documents modified after the stored cursor (ascending, paginated) and send them to
/v1/connector/ingest. Push: lease outbox events from the API, upsert them into ERPNext idempotently (existing
ERPNext name first, otherwise de-duplicate by email / reference), then acknowledge success or a classified failure.
"""

import argparse
import json
import logging
import os
import secrets
import time
from typing import Any

import httpx

from app.core.config import get_settings
from app.erp.client import ErpClient, ErpError
from app.routers.connector import sign

log = logging.getLogger("honeish.connector")

PULL_FIELDS: dict[str, list[str]] = {
    "Item": [
        "name",
        "item_name",
        "item_group",
        "stock_uom",
        "disabled",
        "has_batch_no",
        "has_variants",
        "variant_of",
        "description",
        "modified",
    ],
    "Item Price": [
        "name",
        "item_code",
        "price_list",
        "price_list_rate",
        "currency",
        "selling",
        "valid_from",
        "valid_upto",
        "modified",
    ],
    "Batch": [
        "name",
        "item",
        "manufacturing_date",
        "expiry_date",
        "disabled",
        "batch_qty",
        "creation",
        "modified",
    ],
    "Bin": [
        "name",
        "item_code",
        "warehouse",
        "actual_qty",
        "reserved_qty",
        "projected_qty",
        "stock_value",
        "valuation_rate",
        "modified",
    ],
    "Sales Invoice": [
        "name",
        "customer",
        "posting_date",
        "base_net_total",
        "base_total_taxes_and_charges",
        "base_grand_total",
        "outstanding_amount",
        "is_return",
        "currency",
        "docstatus",
        "status",
        "modified",
    ],
    "Sales Order": [
        "name",
        "customer",
        "transaction_date",
        "base_grand_total",
        "docstatus",
        "status",
        "modified",
    ],
    "Purchase Order": [
        "name",
        "supplier",
        "transaction_date",
        "grand_total",
        "docstatus",
        "status",
        "modified",
    ],
    "Work Order": ["name", "production_item", "qty", "produced_qty", "status", "docstatus", "modified"],
    "Customer": ["name", "customer_group", "territory", "customer_type", "modified"],
    "Lead": ["name", "status", "modified"],
}
FULL_DOC = {"Quality Inspection", "User"}  # child tables (readings, roles) need the full document


class ApiClient:
    def __init__(self, base_url: str, key: str, transport: httpx.BaseTransport | None = None) -> None:
        self.http = httpx.Client(base_url=base_url.rstrip("/"), timeout=30, transport=transport)
        self.key = key

    def call(self, method: str, path: str, body: Any = None) -> dict:
        raw = json.dumps(body if body is not None else {}, separators=(",", ":"), default=str).encode()
        ts = str(int(time.time()))
        nonce = secrets.token_hex(16)  # makes every signature unique (server rejects replays)
        payload = raw if method != "GET" else b""
        r = self.http.request(
            method,
            path,
            content=payload or None,
            headers={
                "content-type": "application/json",
                "x-honeish-timestamp": ts,
                "x-honeish-nonce": nonce,
                "x-honeish-signature": sign(self.key, ts, payload, nonce),
            },
        )
        r.raise_for_status()
        return r.json()

    def upload(self, path: str, pdf: bytes) -> None:
        boundary = secrets.token_hex(12)
        body = (
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="invoice.pdf"\r\n'
                f"Content-Type: application/pdf\r\n\r\n"
            ).encode()
            + pdf
            + f"\r\n--{boundary}--\r\n".encode()
        )
        ts, nonce = str(int(time.time())), secrets.token_hex(16)
        r = self.http.post(
            path,
            content=body,
            headers={
                "content-type": f"multipart/form-data; boundary={boundary}",
                "x-honeish-timestamp": ts,
                "x-honeish-nonce": nonce,
                "x-honeish-signature": sign(self.key, ts, body, nonce),
            },
        )
        r.raise_for_status()


class Connector:
    def __init__(self, erp: ErpClient, api: ApiClient, page: int = 200) -> None:
        self.erp, self.api, self.page = erp, api, page

    # ------------------------------------------------------------ pull
    def pull(self, doctype: str, cursor: str | None) -> int:
        total = 0
        while True:
            filters = [["modified", ">", cursor]] if cursor else None
            if doctype in FULL_DOC:
                extra = (
                    [["name", "!=", "Guest"], ["name", "!=", "Administrator"]] if doctype == "User" else []
                )
                stubs = self.erp.get_list(
                    doctype, fields=["name", "modified"], filters=(filters or []) + extra, limit=self.page
                )
                records = [self._full(doctype, s["name"]) for s in stubs]
            else:
                records = self.erp.get_list(
                    doctype, fields=PULL_FIELDS[doctype], filters=filters, limit=self.page
                )
            if not records:
                return total
            cursor = str(records[-1]["modified"])
            self.api.call(
                "POST", "/v1/connector/ingest", {"doctype": doctype, "records": records, "cursor": cursor}
            )
            total += len(records)
            if len(records) < self.page:
                return total

    def _full(self, doctype: str, name: str) -> dict:
        doc = self.erp.get_doc(doctype, name)
        if doctype == "User":
            return {
                "name": doc["name"],
                "email": doc.get("email"),
                "full_name": doc.get("full_name"),
                "enabled": doc.get("enabled"),
                "modified": doc.get("modified"),
                "roles": [r["role"] for r in doc.get("roles", [])],
            }
        return doc

    def pull_all(self) -> dict:
        cursors = self.api.call("GET", "/v1/connector/cursors")
        config = self.api.call("GET", "/v1/connector/config")
        out = {}
        for doctype in config["doctypes"]:
            try:
                out[doctype] = self.pull(doctype, cursors.get(doctype))
                self.api.call("POST", "/v1/connector/status", {"doctype": doctype, "status": "ok"})
            except ErpError as exc:
                out[doctype] = f"error: {exc}"
                self.api.call(
                    "POST", "/v1/connector/status", {"doctype": doctype, "status": "error", "error": str(exc)}
                )
        return out

    # ------------------------------------------------------------ push
    def upsert_lead(self, body: dict) -> dict:
        lead_doc = body["lead"]
        name = body.get("erp_lead")
        if name is None:  # de-duplicate: an ERPNext lead with the same email is the same person
            found = self.erp.find_one("Lead", [["email_id", "=", lead_doc["email_id"]]])
            name = found["name"] if found else None
        if name:
            self.erp.update("Lead", name, {k: v for k, v in lead_doc.items() if k != "email_id"})
        else:
            name = self.erp.insert("Lead", lead_doc)["name"]
        result = {"erp_lead": name}
        if body["items"] and not body.get("erp_opportunity"):
            opp = self.erp.insert(
                "Opportunity",
                {
                    "opportunity_from": "Lead",
                    "party_name": name,
                    "opportunity_type": "Sales",
                    "items": [
                        {"item_code": i["item_code"], "qty": i["qty"], "rate": i.get("rate", 0)}
                        for i in body["items"]
                    ],
                },
            )
            result["erp_opportunity"] = opp["name"]
        return result

    def upsert_issue(self, body: dict) -> dict:
        name = body.get("erp_issue")
        if name is None:
            found = self.erp.find_one("Issue", [["subject", "like", f"[{body['reference']}]%"]])
            name = found["name"] if found else None
        if name:
            self.erp.update("Issue", name, {"status": body["issue"]["status"]})
        else:
            name = self.erp.insert("Issue", body["issue"])["name"]
        return {"erp_issue": name}

    # ------------------------------------------------------------ commerce
    company = os.environ.get("HONEISH_ERP_COMPANY", "HONEISH DEMO COMPANY")
    abbr = os.environ.get("HONEISH_ERP_COMPANY_ABBR", "HDEMO")

    def ensure_customer(self, body: dict) -> str:
        if body.get("erp_customer"):
            return body["erp_customer"]
        c = body["customer"]
        found = self.erp.find_one("Customer", [["email_id", "=", c["email"]]])
        if found:
            return found["name"]
        doc = self.erp.insert(
            "Customer",
            {
                "customer_name": c["name"][:140],
                "customer_type": c["type"],
                "customer_group": c["group"],
                "territory": "India" if not c.get("demo") else "DEMO South India",
                "email_id": c["email"],
                **({"mobile_no": c["phone"]} if c.get("phone") else {}),
            },
        )
        return doc["name"]

    def upsert_customer(self, body: dict) -> dict:
        return {"erp_customer": self.ensure_customer(body)}

    def _find(self, doctype: str, number: str, extra: list | None = None) -> str | None:
        hit = self.erp.find_one(doctype, [["po_no", "=", number], ["docstatus", "=", 1], *(extra or [])])
        return hit["name"] if hit else None

    def submit_order(self, body: dict) -> dict:
        customer = self.ensure_customer(body)
        so = body.get("erp_sales_order") or self._find("Sales Order", body["number"])
        if not so:
            day = body["posting_date"]
            taxes = [
                {
                    "charge_type": "On Net Total",
                    "account_head": f"DEMO Output Tax - {self.abbr}",
                    "rate": 5,
                    "description": "DEMO tax (synthetic rate)",
                }
            ]
            if body["shipping"]:
                taxes.append(
                    {
                        "charge_type": "Actual",
                        "account_head": f"Freight and Forwarding Charges - {self.abbr}",
                        "tax_amount": body["shipping"],
                        "description": "Shipping",
                    }
                )
            doc = {
                "customer": customer,
                "company": self.company,
                "transaction_date": day,
                "delivery_date": day,
                "po_no": body["number"],
                "selling_price_list": "DEMO Wholesale" if body["kind"] == "wholesale" else "Standard Selling",
                "set_warehouse": f"DEMO Main Store - {self.abbr}",
                "apply_discount_on": "Net Total",
                "discount_amount": body["discount"],
                "taxes": taxes,
                "items": [
                    {"item_code": i["item_code"], "qty": i["qty"], "rate": i["rate"], "delivery_date": day}
                    for i in body["items"]
                ],
            }
            so = self.erp.submit_new("Sales Order", doc)["name"]
        return {"erp_customer": customer, "erp_sales_order": so}

    def invoice_order(self, body: dict) -> dict:
        so = body.get("erp_sales_order") or self._find("Sales Order", body["number"])
        if not so:
            raise ErpError("Sales Order not created yet", retryable=True)
        si = body.get("erp_sales_invoice") or self._find(
            "Sales Invoice", body["number"], [["is_return", "=", 0]]
        )
        if not si:
            doc = self.erp.method(
                "erpnext.selling.doctype.sales_order.sales_order.make_sales_invoice", source_name=so
            )
            day = body.get("paid_on") or body["posting_date"]
            doc.update({"posting_date": day, "set_posting_time": 1, "due_date": day, "docstatus": 1})
            si = self.erp.insert("Sales Invoice", doc)["name"]
        pe = body.get("erp_payment_entry") or (
            self.erp.find_one(
                "Payment Entry",
                [
                    ["reference_no", "=", body["number"]],
                    ["docstatus", "=", 1],
                    ["payment_type", "=", "Receive"],
                ],
            )
            or {}
        ).get("name")
        if not pe:
            doc = self.erp.method(
                "erpnext.accounts.doctype.payment_entry.payment_entry.get_payment_entry",
                dt="Sales Invoice",
                dn=si,
            )
            day = body.get("paid_on") or body["posting_date"]
            doc.update(
                {
                    "mode_of_payment": "DEMO Online Gateway",
                    "reference_no": body["number"],
                    "reference_date": day,
                    "posting_date": day,
                    "remarks": f"Website payment {body.get('payment_ref') or ''} for {body['number']}",
                    "docstatus": 1,
                }
            )
            pe = self.erp.insert("Payment Entry", doc)["name"]
        if not body.get("invoice_pdf"):
            pdf = self.erp.pdf("Sales Invoice", si)
            if not pdf:  # documents above are found again on retry, so retrying only redoes the PDF
                raise ErpError("Invoice PDF not ready yet", retryable=True)
            self.api.upload(f"/v1/connector/orders/{body['number']}/invoice", pdf)
        return {"erp_sales_order": so, "erp_sales_invoice": si, "erp_payment_entry": pe}

    def deliver_order(self, body: dict) -> dict:
        so = body.get("erp_sales_order") or self._find("Sales Order", body["number"])
        if not so:
            raise ErpError("Sales Order not created yet", retryable=True)
        dn = body.get("erp_delivery_note") or self._find(
            "Delivery Note", body["number"], [["is_return", "=", 0]]
        )
        if not dn:
            doc = self.erp.method(
                "erpnext.selling.doctype.sales_order.sales_order.make_delivery_note", source_name=so
            )
            doc.update(
                {
                    "posting_date": body.get("ship_date") or body["posting_date"],
                    "set_posting_time": 1,
                    "docstatus": 1,
                }
            )
            dn = self.erp.insert("Delivery Note", doc)["name"]
        return {"erp_delivery_note": dn}

    def cancel_order(self, body: dict) -> dict:
        so = body.get("erp_sales_order") or self._find("Sales Order", body["number"])
        if so and not (
            body.get("erp_sales_invoice")
            or self._find("Sales Invoice", body["number"], [["is_return", "=", 0]])
        ):
            self.erp.cancel("Sales Order", so)
            return {"erp_sales_order": so, "cancelled": True}
        if so:  # invoiced: money is reversed by the credit note; closing releases the reserved stock
            self.erp.method(
                "erpnext.selling.doctype.sales_order.sales_order.update_status", status="Closed", name=so
            )
            return {"erp_sales_order": so, "closed": True}
        return {"cancelled": False}

    def refund_order(self, body: dict) -> dict:
        refund = body.get("refund") or {}
        si = body.get("erp_sales_invoice") or self._find(
            "Sales Invoice", body["number"], [["is_return", "=", 0]]
        )
        if not si:
            raise ErpError("Sales Invoice not created yet", retryable=True)
        if not refund.get("full"):
            return {
                "manual": f"Partial refund of {refund.get('amount')} needs a manual credit note in ERPNext."
            }
        cn = body.get("erp_credit_note") or (
            self.erp.find_one("Sales Invoice", [["return_against", "=", si], ["docstatus", "=", 1]]) or {}
        ).get("name")
        if not cn:
            doc = self.erp.method(
                "erpnext.accounts.doctype.sales_invoice.sales_invoice.make_sales_return", source_name=si
            )
            doc.update(
                {
                    "posting_date": refund.get("date") or body["posting_date"],
                    "set_posting_time": 1,
                    "docstatus": 1,
                }
            )
            cn = self.erp.insert("Sales Invoice", doc)["name"]
            try:
                pe = self.erp.method(
                    "erpnext.accounts.doctype.payment_entry.payment_entry.get_payment_entry",
                    dt="Sales Invoice",
                    dn=cn,
                )
                pe.update(
                    {
                        "mode_of_payment": "DEMO Online Gateway",
                        "reference_no": f"{body['number']}-refund",
                        "reference_date": refund.get("date") or body["posting_date"],
                        "posting_date": refund.get("date") or body["posting_date"],
                        "docstatus": 1,
                    }
                )
                self.erp.insert("Payment Entry", pe)
            except ErpError:
                pass  # the credit note stands; the refund payment can be recorded manually
        return {"erp_credit_note": cn}

    def push(self) -> dict:
        done = failed = 0
        while True:
            events = self.api.call("POST", "/v1/connector/outbox/lease", {})["events"]
            if not events:
                return {"done": done, "failed": failed}
            for e in events:
                try:
                    handler = {
                        "erp.lead.upsert": self.upsert_lead,
                        "erp.issue.upsert": self.upsert_issue,
                        "erp.customer.upsert": self.upsert_customer,
                        "erp.order.submit": self.submit_order,
                        "erp.order.paid": self.invoice_order,
                        "erp.order.shipped": self.deliver_order,
                        "erp.order.cancelled": self.cancel_order,
                        "erp.order.refunded": self.refund_order,
                    }[e["topic"]]
                    result = handler(e["body"])
                    self.api.call(
                        "POST", f"/v1/connector/outbox/{e['id']}/ack", {"ok": True, "result": result}
                    )
                    done += 1
                except (ErpError, httpx.HTTPStatusError) as exc:
                    # one event failing never stalls the batch; it is retried with backoff or dead-lettered
                    retryable = getattr(exc, "retryable", True)
                    self.api.call(
                        "POST",
                        f"/v1/connector/outbox/{e['id']}/ack",
                        {"ok": False, "error": str(exc)[:500], "retryable": retryable},
                    )
                    failed += 1
            if len(events) < 20:
                return {"done": done, "failed": failed}

    def cycle(self) -> dict:
        return {"push": self.push(), "pull": self.pull_all()}


def build() -> Connector:
    s = get_settings()
    if not (s.erp_api_key and s.erp_api_secret):
        raise SystemExit("HONEISH_ERP_API_KEY and HONEISH_ERP_API_SECRET are required (see docs/erpnext.md).")
    import os

    api_url = os.environ.get("HONEISH_CONNECTOR_API_URL", "http://127.0.0.1:8000")
    return Connector(
        ErpClient(s.erp_url, s.erp_api_key, s.erp_api_secret, site=s.erp_site, timeout=s.erp_timeout_seconds),
        ApiClient(api_url, s.connector_key),
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval", type=int, default=60)
    args = parser.parse_args()
    connector = build()
    while True:
        try:
            log.info("cycle %s", connector.cycle())
        except (httpx.HTTPError, ErpError) as exc:
            log.warning(
                "cycle failed: %s", exc
            )  # retried on the next cycle; outbox events keep their lease/backoff
        if args.once:
            return
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
