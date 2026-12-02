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
    "Batch": ["name", "item", "manufacturing_date", "expiry_date", "disabled", "modified"],
    "Bin": ["name", "item_code", "warehouse", "actual_qty", "reserved_qty", "projected_qty", "modified"],
    "Sales Invoice": [
        "name",
        "customer",
        "posting_date",
        "base_net_total",
        "base_total_taxes_and_charges",
        "base_grand_total",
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
                    "items": [{"item_code": i["item_code"], "qty": i["qty"]} for i in body["items"]],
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

    def push(self) -> dict:
        done = failed = 0
        while True:
            events = self.api.call("POST", "/v1/connector/outbox/lease", {})["events"]
            if not events:
                return {"done": done, "failed": failed}
            for e in events:
                try:
                    handler = self.upsert_lead if e["topic"] == "erp.lead.upsert" else self.upsert_issue
                    result = handler(e["body"])
                    self.api.call(
                        "POST", f"/v1/connector/outbox/{e['id']}/ack", {"ok": True, "result": result}
                    )
                    done += 1
                except ErpError as exc:
                    self.api.call(
                        "POST",
                        f"/v1/connector/outbox/{e['id']}/ack",
                        {"ok": False, "error": str(exc), "retryable": exc.retryable},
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
